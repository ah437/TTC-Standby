"""Copy the tested tables to Snowflake, then check that nothing changed on the way.

PostgreSQL is the workshop, where data is cleaned and tested. Snowflake is the
front counter, where Power BI and analysts get the finished tables without
needing a database on their own computer.

    python -m standby publish            uses your Snowflake account (see .env.example)
    python -m standby publish-local      same SQL against a local stand-in, no account needed
"""
import logging
import os
import re
import tempfile
from contextlib import nullcontext
from pathlib import Path

import pandas as pd
import snowflake.connector

from . import db
from .config import ROOT

log = logging.getLogger(__name__)
SQL = ROOT / "snowflake"
RESULTS = SQL / "results"

# Column order must match the tables in snowflake/02_objects.sql.
TABLES = {
    "dim_station": "select station_id, station_name, primary_line, lines, is_interchange, weekday_usage, "
                   "latitude, longitude from marts.dim_station order by station_id",
    "dim_shift": "select shift_id, shift_name, day_type, daypart, start_hour, end_hour, hours_per_day "
                 "from marts.dim_shift order by shift_id",
    "dim_delay_code": "select delay_code, description, category, is_crew_addressable, is_in_published_list "
                      "from marts.dim_delay_code order by delay_code",
    "fct_incident": "select incident_id, service_date, shift_id, service_hour, station_id, line, delay_code, "
                    "delay_minutes, gap_minutes from marts.fct_incident order by service_date, incident_id",
}
CHECK = ("select count(*), sum(delay_minutes), count(distinct station_id), "
         "min(service_date), max(service_date) from {schema}.fct_incident")


def statements(text: str) -> list[str]:
    """Split a SQL file on semicolons, ignoring comment lines."""
    code = "\n".join(line for line in text.splitlines() if not line.strip().startswith("--"))
    return [part.strip() for part in code.split(";") if part.strip()]


def questions(text: str) -> dict[str, str]:
    """Read the named queries in 05_questions.sql."""
    parts = re.split(r"^-- name: (\w+)$", text, flags=re.MULTILINE)[1:]
    return {name: statements(body)[0] for name, body in zip(parts[::2], parts[1::2], strict=True)}


def connect():
    missing = [k for k in ("SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER", "SNOWFLAKE_PASSWORD") if not os.getenv(k)]
    if missing:
        raise SystemExit(f"Set {', '.join(missing)} first, or try: python -m standby publish-local")
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"], user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"], role=os.getenv("SNOWFLAKE_ROLE"),
        warehouse=os.getenv("SNOWFLAKE_WAREHOUSE", "STANDBY_WH"))


def run_file(cur, name: str) -> None:
    for statement in statements((SQL / name).read_text()):
        cur.execute(statement)
    log.info("ran %s", name)


def load_landing(cur, folder: Path) -> None:
    for name, sql in TABLES.items():
        path = folder / f"{name}.csv"
        frame = db.read(sql)
        # Lines are blank for system-wide incidents, which pandas would write as 1.0 and 2.0.
        for column in frame.select_dtypes("float"):
            if column in {"line", "primary_line", "weekday_usage"}:
                frame[column] = frame[column].astype("Int64")
        frame.to_csv(path, index=False)
        cur.execute(f"put 'file://{path.as_posix()}' @landing.files auto_compress=true overwrite=true")
        cur.execute(f"truncate table landing.{name}")
        cur.execute(f"copy into landing.{name} from @landing.files/{name}.csv.gz "
                    "file_format=(type=csv skip_header=1 field_optionally_enclosed_by='\"') force=true")
        log.info("copied %-15s %7d rows", name, len(frame))


def reconcile(cur) -> None:
    """The totals in Snowflake must equal the totals in PostgreSQL."""
    expected = [str(v) for v in db.read(CHECK.format(schema="marts")).iloc[0]]
    actual = [str(v) for v in cur.execute(CHECK.format(schema="analytics")).fetchone()]
    if expected != actual:
        raise RuntimeError(f"Snowflake does not match PostgreSQL: {actual} instead of {expected}")
    log.info("reconciled: %s incidents, %s delay minutes in both databases", *actual[:2])


def answer(cur) -> None:
    RESULTS.mkdir(exist_ok=True)
    for name, sql in questions((SQL / "05_questions.sql").read_text()).items():
        rows = cur.execute(sql).fetchall()
        columns = [c[0].lower() for c in cur.description]
        pd.DataFrame(rows, columns=columns).to_csv(RESULTS / f"{name}.csv", index=False)
        log.info("answered %s", name)


def run(local: bool = False) -> None:
    if local:
        import fakesnow
        stand_in = fakesnow.patch()
    else:
        stand_in = nullcontext()
    with stand_in, tempfile.TemporaryDirectory() as folder:
        conn = snowflake.connector.connect() if local else connect()
        cur = conn.cursor()
        run_file(cur, "02_objects.sql")
        load_landing(cur, Path(folder))
        run_file(cur, "03_merge.sql")
        reconcile(cur)
        run_file(cur, "04_views.sql")
        answer(cur)
        conn.close()


def run_local() -> None:
    run(local=True)
