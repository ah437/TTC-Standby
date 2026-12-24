"""The Snowflake SQL, run against a local stand-in so no account is needed."""
import fakesnow
import pytest
import snowflake.connector

from standby.publish import SQL, questions, run_file, statements


def test_statements_ignore_comments():
    assert statements("-- one; two\nselect 1;\n\nselect 2;\n") == ["select 1", "select 2"]


def test_every_question_has_a_query():
    found = questions((SQL / "05_questions.sql").read_text())
    assert len(found) == 3
    assert all(sql.startswith(("with", "select")) for sql in found.values())


@pytest.fixture
def cur():
    with fakesnow.patch():
        cursor = snowflake.connector.connect().cursor()
        run_file(cursor, "02_objects.sql")
        yield cursor


def land(cur, rows):
    cur.execute("truncate table landing.fct_incident")
    for incident, minutes in rows:
        cur.execute(f"insert into landing.fct_incident values "
                    f"('{incident}', '2026-01-05', 1, 8, 1, null, 'MUI', {minutes}, 9)")


def stored(cur):
    return {r[0]: int(r[1]) for r in
            cur.execute("select incident_id, delay_minutes from analytics.fct_incident").fetchall()}


def test_merge_adds_corrects_and_removes(cur):
    land(cur, [("a", 5), ("b", 7)])
    run_file(cur, "03_merge.sql")
    assert stored(cur) == {"a": 5, "b": 7}
    land(cur, [("a", 12), ("c", 3)])     # a corrected, b withdrawn, c new
    run_file(cur, "03_merge.sql")
    assert stored(cur) == {"a": 12, "c": 3}


def test_merge_leaves_unchanged_rows_alone(cur):
    land(cur, [("a", 5)])
    run_file(cur, "03_merge.sql")
    first = cur.execute("select updated_at from analytics.fct_incident").fetchone()
    run_file(cur, "03_merge.sql")
    assert cur.execute("select updated_at from analytics.fct_incident").fetchone() == first
