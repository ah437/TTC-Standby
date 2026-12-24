"""Replay history: would each policy have put crews in the right places?

For every month from January 2023, each policy picks its posts using only data
that would have been published by then. The posts are scored on the delay
minutes that actually followed. Hindsight, which plans with the answer in hand,
sets the ceiling.
"""
import logging
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_poisson_deviance

from . import db
from .config import BACKTEST_START, MAX_CREWS, REACH_STOPS, REFERENCE
from .forecast import FEATURES, build_features, make_models
from .network import build_edges, stops_between
from .planner import choose_posts, coverage

log = logging.getLogger(__name__)
HISTORY, LONG_HISTORY = "12-month history", "24-month history"
BUSIEST, HINDSIGHT = "Busiest stations", "Hindsight"


def load_inputs():
    stations = db.read(
        "select station_id, station_name, primary_line, is_interchange, weekday_usage, "
        "latitude, longitude from marts.dim_station where station_id > 0 order by station_id"
    )
    grid = db.read("select * from marts.fct_station_shift_month")
    grid["month_start"] = pd.to_datetime(grid["month_start"])
    lines = pd.read_csv(REFERENCE / "line_stations.csv")
    stops = stops_between(stations["station_name"].tolist(), build_edges(lines))
    return stations, grid, stops


def walk_forward(features: pd.DataFrame, start: str = BACKTEST_START) -> pd.DataFrame:
    """Refit every month on the past only, then predict that month."""
    usable = features.dropna(subset=FEATURES).copy()
    months = sorted(usable.loc[usable["month_start"] >= start, "month_start"].unique())
    out = []
    for month in months:
        # The latest target the planner could have seen is two months back.
        train = usable[usable["month_start"] <= month - pd.DateOffset(months=2)]
        test = usable[usable["month_start"] == month].copy()
        test[HISTORY] = test["minutes_12m"]
        test[LONG_HISTORY] = test["minutes_24m"]
        for name, model in make_models().items():
            model.fit(train[FEATURES], train["minutes_per_day"])
            test[name] = model.predict(test[FEATURES])
        out.append(test)
    return pd.concat(out, ignore_index=True)


def score_forecasts(predictions: pd.DataFrame) -> pd.DataFrame:
    actual = predictions["minutes_per_day"]
    rows = []
    for name in (HISTORY, LONG_HISTORY, *make_models()):
        guess = predictions[name].clip(lower=1e-4)
        rows.append({
            "method": name,
            "mae": mean_absolute_error(actual, guess),
            "poisson_deviance": mean_poisson_deviance(actual, guess),
            "bias": float(guess.mean() / actual.mean() - 1),
        })
    return pd.DataFrame(rows)


def _score_block(args):
    month, shift, block, usage, reach, crews_range, ids, target = args
    actual = block[target].to_numpy(dtype=float)
    if actual.sum() == 0:
        return []
    plans = {BUSIEST: usage, HISTORY: block[HISTORY].to_numpy(),
             LONG_HISTORY: block[LONG_HISTORY].to_numpy(), HINDSIGHT: actual}
    plans |= {name: block[name].to_numpy() for name in make_models()}
    rows = []
    for policy, weights in plans.items():
        for crews in crews_range:
            posts = choose_posts(weights, reach, crews)
            rows.append((month, shift, policy, crews, coverage(actual, reach, posts),
                         actual.sum(), "|".join(str(ids[p]) for p in posts)))
    return rows


def replay(predictions, stations, stops, reach_stops=REACH_STOPS,
           crews_range=range(1, MAX_CREWS + 1), target="crew_minutes", workers=2) -> pd.DataFrame:
    reach = stops <= reach_stops
    ids = stations["station_id"].tolist()
    usage = stations["weekday_usage"].to_numpy(dtype=float)
    jobs = [
        (month, shift, block.sort_values("station_id"), usage, reach, crews_range, ids, target)
        for (month, shift), block in predictions.groupby(["month_start", "shift_id"])
    ]
    with ProcessPoolExecutor(workers) as pool:
        rows = [row for chunk in pool.map(_score_block, jobs, chunksize=4) for row in chunk]
    return pd.DataFrame(rows, columns=["month_start", "shift_id", "policy", "crews",
                                       "covered_minutes", "total_minutes", "post_ids"])


def paired_interval(results: pd.DataFrame, policy: str, against: str, crews: int,
                    draws: int = 5000, seed: int = 7) -> dict:
    """Bootstrap the coverage gap between two policies, resampling whole months."""
    part = results[results["crews"] == crews]
    wide = part.pivot_table(index="month_start", columns="policy",
                            values="covered_minutes", aggfunc="sum")
    total = part[part["policy"] == policy].groupby("month_start")["total_minutes"].sum()
    gap, total = (wide[policy] - wide[against]).to_numpy(), total.to_numpy()
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(gap), size=(draws, len(gap)))
    samples = gap[pick].sum(axis=1) / total[pick].sum(axis=1)
    low, high = np.quantile(samples, [0.025, 0.975])
    return {"policy": policy, "against": against, "crews": crews,
            "difference": gap.sum() / total.sum(), "low": low, "high": high}


def run() -> None:
    stations, grid, stops = load_inputs()
    features = build_features(
        grid.merge(stations[["station_id", "primary_line", "is_interchange", "weekday_usage"]],
                   on="station_id"),
        stops, stations["station_id"].tolist())
    predictions = walk_forward(features)
    scores = score_forecasts(predictions)
    log.info("forecast scores\n%s", scores.round(4).to_string(index=False))
    results = replay(predictions, stations, stops)
    gaps = pd.DataFrame([
        paired_interval(results, policy, against, crews)
        for crews in range(1, MAX_CREWS + 1)
        for policy, against in ((LONG_HISTORY, BUSIEST), (LONG_HISTORY, HISTORY),
                                ("Gradient boosting", HISTORY),
                                ("Gradient boosting", LONG_HISTORY),
                                ("Poisson regression", LONG_HISTORY))
    ])
    db.write(predictions[["month_start", "shift_id", "station_id", "minutes_per_day",
                          HISTORY, LONG_HISTORY, *make_models()]]
             .rename(columns={HISTORY: "history_12m", LONG_HISTORY: "history_24m",
                              "Poisson regression": "poisson_regression",
                              "Gradient boosting": "gradient_boosting"}), "planning.forecasts")
    db.write(scores, "planning.forecast_scores")
    db.write(results, "planning.policy_backtest")
    db.write(gaps, "planning.policy_gaps")
