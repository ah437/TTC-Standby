"""The most important test here: a plan must never see the future."""
import numpy as np
import pandas as pd

from standby.forecast import FEATURES, build_features


def make_grid(months=40):
    rng = np.random.default_rng(1)
    dates = pd.date_range("2020-01-01", periods=months, freq="MS")
    rows = [(d, 1, s, d.days_in_month, int(rng.poisson(20)), int(rng.poisson(4)))
            for d in dates for s in (1, 2, 3)]
    grid = pd.DataFrame(rows, columns=["month_start", "shift_id", "station_id", "days_in_month",
                                       "crew_minutes", "crew_delays"])
    return grid.assign(primary_line=1, is_interchange=False, weekday_usage=1000)


STOPS = np.array([[0, 1, 2], [1, 0, 1], [2, 1, 0]])


def planned(grid, month):
    features = build_features(grid, STOPS, [1, 2, 3])
    return features[features["month_start"] == month]


def test_features_ignore_unpublished_months():
    grid = make_grid()
    plan_month = grid["month_start"].max()
    tampered = grid.copy()
    # The month being planned and the one before it are not published yet.
    hidden = tampered["month_start"] >= plan_month - pd.DateOffset(months=1)
    tampered.loc[hidden, ["crew_minutes", "crew_delays"]] = 99_999
    before, after = (
        planned(g, plan_month)[FEATURES]
        for g in (grid, tampered))
    pd.testing.assert_frame_equal(before, after)


def test_latest_published_month_is_used():
    grid = make_grid()
    plan_month = grid["month_start"].max()
    changed = grid.copy()
    changed.loc[changed["month_start"] == plan_month - pd.DateOffset(months=2), "crew_minutes"] += 500
    before, after = (
        planned(g, plan_month)["minutes_3m"]
        for g in (grid, changed))
    assert (after.to_numpy() > before.to_numpy()).all()


def test_history_is_per_day():
    grid = make_grid().assign(crew_minutes=lambda d: d["days_in_month"] * 2)
    out = build_features(grid, STOPS, [1, 2, 3]).dropna()
    assert np.allclose(out["minutes_12m"], 2) and np.allclose(out["nearby_12m"], 2)
