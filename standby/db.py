"""Small helpers for reading from and writing to the warehouse."""
import warnings

import pandas as pd
import psycopg2

from .config import DATABASE_URL
from .load import copy_frame


def read(sql: str) -> pd.DataFrame:
    with psycopg2.connect(DATABASE_URL) as conn, warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)  # pandas prefers SQLAlchemy; not needed here
        return pd.read_sql(sql, conn)


def write(frame: pd.DataFrame, table: str) -> None:
    schema = table.split(".")[0]
    with psycopg2.connect(DATABASE_URL) as conn, conn.cursor() as cur:
        cur.execute(f"create schema if not exists {schema}")
        copy_frame(cur, frame, table)
