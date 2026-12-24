"""Loading against a real PostgreSQL database. Skipped when none is running."""
import psycopg2
import pytest

from standby import load
from standby.config import DATABASE_URL

NAME = "ttc-test-file.csv"


@pytest.fixture
def conn():
    try:
        connection = psycopg2.connect(DATABASE_URL)
    except psycopg2.OperationalError:
        pytest.skip("no database")
    with connection, connection.cursor() as cur:
        cur.execute(load.SCHEMA)
    yield connection
    with connection, connection.cursor() as cur:
        for table in ("subway_delays", "rejected_rows", "load_audit"):
            cur.execute(f"delete from raw.{table} where source_file = %s", (NAME,))
    connection.close()


def count(conn, table="subway_delays", extra=""):
    with conn, conn.cursor() as cur:
        cur.execute(f"select count(*) from raw.{table} where source_file = %s {extra}", (NAME,))
        return cur.fetchone()[0]


def test_rerun_skips_and_change_replaces(conn, tmp_path, make_sample):
    path = tmp_path / NAME
    make_sample(200).to_csv(path, index=False)
    assert load.load_file(conn, path) == "loaded"
    assert load.load_file(conn, path) == "skipped"
    assert count(conn) == 200
    make_sample(230).to_csv(path, index=False)
    assert load.load_file(conn, path) == "loaded"
    assert count(conn) == 230


def test_failed_load_keeps_the_old_rows_and_is_recorded(conn, tmp_path, make_sample):
    path = tmp_path / NAME
    make_sample(200).to_csv(path, index=False)
    load.load_file(conn, path)
    make_sample(50).drop(columns="Code").to_csv(path, index=False)
    with pytest.raises(ValueError):
        load.load_file(conn, path)
    assert count(conn) == 200
    assert count(conn, "load_audit", "and status = 'failed'") == 1


def test_bad_row_is_kept_with_a_reason(conn, tmp_path, make_sample):
    frame = make_sample(200)
    frame.loc[5, "Time"] = "noon"
    path = tmp_path / NAME
    frame.to_csv(path, index=False)
    load.load_file(conn, path)
    assert (count(conn), count(conn, "rejected_rows")) == (199, 1)
