"""Load the raw files and reference tables into the `raw` schema of PostgreSQL.

Delay files load incrementally and every attempt is written to raw.load_audit.
"""
import io
import logging
from pathlib import Path

import pandas as pd
import psycopg2

from .config import DATABASE_URL, RAW, REFERENCE
from .contract import conform, split_rejects
from .extract import sha256, verify_manifest
from .stations import resolve

log = logging.getLogger(__name__)

SCHEMA = """
create schema if not exists raw;
create table if not exists raw.subway_delays (
    incident_date text, incident_time text, day_name text, location_text text, delay_code text,
    min_delay text, min_gap text, bound text, line_text text, vehicle text,
    source_file text not null, source_row bigint not null,
    primary key (source_file, source_row));
create table if not exists raw.rejected_rows (
    source_file text not null, source_row bigint not null, reason text not null, row_data text);
create table if not exists raw.load_audit (
    load_id bigint generated always as identity primary key,
    source_file text not null, sha256 text not null, status text not null,
    rows_loaded integer, rows_rejected integer, message text,
    loaded_at timestamptz not null default now());
"""


def read_file(path: Path) -> pd.DataFrame:
    """Read one file as text. Older workbooks have a sheet per month."""
    if path.suffix == ".xlsx":
        sheets = pd.read_excel(path, sheet_name=None, dtype=str)
        frame = pd.concat(sheets.values(), ignore_index=True)
    else:
        frame = pd.read_csv(path, dtype=str)
    frame = conform(frame, path.name)
    return frame.assign(source_file=path.name, source_row=range(1, len(frame) + 1))


def append(cur, frame: pd.DataFrame, table: str) -> None:
    buffer = io.StringIO()
    frame.to_csv(buffer, index=False, header=False)
    buffer.seek(0)
    cur.copy_expert(f"copy {table} ({', '.join(frame.columns)}) from stdin with (format csv)", buffer)


def record(cur, path: Path, digest: str, status: str, loaded=None, rejected=None, message=None) -> None:
    cur.execute("insert into raw.load_audit (source_file, sha256, status, rows_loaded, rows_rejected, "
                "message) values (%s, %s, %s, %s, %s, %s)",
                (path.name, digest, status, loaded, rejected, message))


def load_file(conn, path: Path) -> str:
    """Load a file once. An unchanged file is skipped and a changed one replaces its own rows.

    Everything for a file happens in one transaction, so a failure leaves the
    previous version in place. Running the step twice gives the same table.
    """
    digest = sha256(path)
    with conn, conn.cursor() as cur:
        cur.execute("select sha256 from raw.load_audit where source_file = %s and status = 'loaded' "
                    "order by load_id desc limit 1", (path.name,))
        previous = cur.fetchone()
        if previous and previous[0] == digest:
            log.info("skipped %-42s unchanged", path.name)
            return "skipped"
    try:
        good, bad = split_rejects(read_file(path), path.name)
        with conn, conn.cursor() as cur:
            for table in ("raw.subway_delays", "raw.rejected_rows"):
                cur.execute(f"delete from {table} where source_file = %s", (path.name,))
            append(cur, good, "raw.subway_delays")
            if len(bad):
                rejected = bad[["source_file", "source_row", "reason"]].assign(
                    row_data=bad.drop(columns=["source_file", "source_row", "reason"]).apply(
                        lambda row: row.to_json(), axis=1))
                append(cur, rejected, "raw.rejected_rows")
            record(cur, path, digest, "loaded", len(good), len(bad))
    except Exception as error:
        with conn, conn.cursor() as cur:
            record(cur, path, digest, "failed", message=str(error)[:500])
        raise
    log.info("loaded  %-42s %6d rows, %d rejected", path.name, len(good), len(bad))
    return "loaded"


def build_aliases(locations: pd.Series) -> pd.DataFrame:
    rows = [resolve(text) for text in sorted(locations.dropna().unique())]
    return pd.DataFrame(
        [(r.raw, r.location_type, r.station) for r in rows],
        columns=["location_text", "location_type", "station"],
    )


def copy_frame(cur, frame: pd.DataFrame, table: str, text_only: bool = False) -> None:
    """Replace a table using COPY, which is far quicker than row-by-row inserts."""
    def sql_type(dtype) -> str:
        if text_only or not pd.api.types.is_numeric_dtype(dtype):
            return "boolean" if pd.api.types.is_bool_dtype(dtype) else "text"
        if pd.api.types.is_bool_dtype(dtype):
            return "boolean"
        return "bigint" if pd.api.types.is_integer_dtype(dtype) else "double precision"

    columns = ", ".join(f'"{c}" {sql_type(t)}' for c, t in frame.dtypes.items())
    cur.execute(f"drop table if exists {table} cascade; create table {table} ({columns})")
    buffer = io.StringIO()
    frame.to_csv(buffer, index=False, header=False)
    buffer.seek(0)
    cur.copy_expert(f"copy {table} from stdin with (format csv)", buffer)


def run() -> None:
    verify_manifest()
    conn = psycopg2.connect(DATABASE_URL)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(SCHEMA)
        paths = sorted(p for p in RAW.glob("ttc-subway-delay-data-*") if p.suffix in {".csv", ".xlsx"})
        for path in paths:
            load_file(conn, path)
        with conn, conn.cursor() as cur:
            cur.execute("select distinct location_text from raw.subway_delays")
            locations = pd.Series([row[0] for row in cur.fetchall()])
            copy_frame(cur, build_aliases(locations), "raw.location_aliases")
            for name in ("delay_codes", "line_stations", "shifts", "weather_hourly"):
                copy_frame(cur, pd.read_csv(REFERENCE / f"{name}.csv"), f"raw.{name}")
    finally:
        conn.close()
