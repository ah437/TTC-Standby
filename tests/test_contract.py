import pandas as pd
import pytest

from standby.contract import ContractError, conform, split_rejects


def test_known_renames_are_accepted(make_sample):
    renamed = make_sample().rename(columns={"Min Delay": "min_delay", "Station": "Location", "Line": "ROUTE"})
    pd.testing.assert_frame_equal(conform(renamed, "f"), conform(make_sample(), "f"))


def test_missing_column_stops_the_load(make_sample):
    with pytest.raises(ContractError, match="delay_code"):
        conform(make_sample().drop(columns="Code"), "f")


@pytest.mark.parametrize("column, value, reason", [
    ("Date", "not a date", "unreadable date"),
    ("Time", "25:99", "unreadable time"),
    ("Station", None, "missing location"),
    ("Min Delay", "-4", "delay is not a whole number"),
    ("Min Delay", "2000", "delay of a day or more"),
])
def test_one_bad_row_is_set_aside(make_sample, column, value, reason):
    frame = make_sample()
    frame.loc[3, column] = value
    good, bad = split_rejects(conform(frame, "f"), "f")
    assert (len(good), bad["reason"].tolist()) == (199, [reason])


def test_many_bad_rows_stop_the_load(make_sample):
    frame = make_sample()
    frame.loc[:9, "Min Delay"] = "five"
    with pytest.raises(ContractError, match="10 of 200"):
        split_rejects(conform(frame, "f"), "f")
