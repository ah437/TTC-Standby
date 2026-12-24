"""Load the raw files and reference tables into the `raw` schema of PostgreSQL."""
import io
import logging

import pandas as pd
import psycopg2

from .config import DATABASE_URL, RAW, REFERENCE
from .extract import verify_manifest
from .stations import resolve

log = logging.getLogger(__name__)

DELAY_COLUMNS = {
    "Date": "incident_date", "Time": "incident_time", "Day": "day_name",
    "Station": "location_text", "Code": "delay_code", "Min Delay": "min_delay",
    "Min Gap": "min_gap", "Bound": "bound", "Line": "line_text", "Vehicle": "vehicle",
}


def read_delays() -> pd.DataFrame:
    """Read every yearly file into one table. Older workbooks have a sheet per month."""
    frames = []
    for path in sorted(RAW.glob("ttc-subway-delay-data-*")):
        if path.suffix == ".xlsx":
            sheets = pd.read_excel(path, sheet_name=None, dtype=str)
            frame = pd.concat(sheets.values(), ignore_index=True)
        else:
            frame = pd.read_csv(path, dtype=str)
        missing = set(DELAY_COLUMNS) - set(frame.columns)
        if missing:
            raise ValueError(f"{path.name} is missing columns: {sorted(missing)}")
        frame = frame[list(DELAY_COLUMNS)].rename(columns=DELAY_COLUMNS)
        frame["source_file"] = path.name
        frame["source_row"] = range(1, len(frame) + 1)
        frames.append(frame)
        log.info("read %-42s %6d rows", path.name, len(frame))
    return pd.concat(frames, ignore_index=True)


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
    delays = read_delays()
    tables = {
        "raw.subway_delays": delays,
        "raw.location_aliases": build_aliases(delays["location_text"]),
        "raw.delay_codes": pd.read_csv(REFERENCE / "delay_codes.csv"),
        "raw.line_stations": pd.read_csv(REFERENCE / "line_stations.csv"),
        "raw.shifts": pd.read_csv(REFERENCE / "shifts.csv"),
        "raw.weather_hourly": pd.read_csv(REFERENCE / "weather_hourly.csv"),
    }
    with psycopg2.connect(DATABASE_URL) as conn, conn.cursor() as cur:
        cur.execute("create schema if not exists raw")
        for name, frame in tables.items():
            copy_frame(cur, frame, name)
            log.info("loaded %-24s %7d rows", name, len(frame))
