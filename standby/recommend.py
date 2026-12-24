"""Build the next plan: the best posts for every shift, crew count and reach."""
import logging

import pandas as pd

from . import db
from .backtest import load_inputs
from .config import MAX_CREWS, PUBLICATION_LAG
from .planner import choose_posts, coverage

log = logging.getLogger(__name__)
PLAN_HISTORY_MONTHS = 24


def run() -> None:
    stations, grid, stops = load_inputs()
    last = grid["month_start"].max()
    plan_month = last + pd.DateOffset(months=PUBLICATION_LAG + 1)
    recent = grid[grid["month_start"] > last - pd.DateOffset(months=PLAN_HISTORY_MONTHS)]
    ids = stations["station_id"].tolist()
    rows, weights = [], []
    for shift, block in recent.groupby("shift_id"):
        sums = block.groupby("station_id")[["crew_minutes", "crew_delays", "days_in_month"]].sum()
        sums = sums.loc[ids]
        per_day = (sums["crew_minutes"] / sums["days_in_month"]).to_numpy()
        for station_id, value, delays in zip(ids, per_day, sums["crew_delays"], strict=True):
            weights.append((shift, station_id, value, int(delays)))
        for reach_stops in (1, 2, 3):
            reach = stops <= reach_stops
            for crews in range(1, MAX_CREWS + 1):
                posts = choose_posts(per_day, reach, crews)
                rows.append((plan_month.date(), shift, reach_stops, crews,
                             "|".join(str(ids[p]) for p in posts),
                             coverage(per_day, reach, posts) / per_day.sum()))
    db.write(pd.DataFrame(rows, columns=["plan_month", "shift_id", "reach_stops", "crews",
                                         "post_ids", "expected_share"]), "planning.next_plan")
    db.write(pd.DataFrame(weights, columns=["shift_id", "station_id", "minutes_per_day",
                                            "delays_24m"]), "planning.station_weights")
    log.info("planned %s from %d months of history", plan_month.strftime("%B %Y"), PLAN_HISTORY_MONTHS)
