"""Forecast crew-addressable delay minutes for each station, shift and month.

Two models are tested against a plain 12-month average:
  * a Poisson regression, which is easy to explain
  * gradient-boosted trees with a Poisson loss, which can find interactions
"""
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import PoissonRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from .config import PUBLICATION_LAG

WINDOWS = (3, 6, 12, 24)
NUMERIC = [f"minutes_{w}m" for w in WINDOWS] + [
    "delays_12m", "nearby_12m", "network_3m", "weekday_usage", "days_in_month",
]
CATEGORICAL = ["shift_id", "calendar_month", "primary_line", "is_interchange"]
FEATURES = NUMERIC + CATEGORICAL


def build_features(grid: pd.DataFrame, stops: np.ndarray, station_ids: list[int],
                   lag: int = PUBLICATION_LAG) -> pd.DataFrame:
    """Add features that use only months already published when the plan is made.

    With a one-month lag, a plan for June is made in May from data to the end of
    April. The lag is what stops the backtest from seeing the future.
    """
    df = grid.sort_values(["shift_id", "station_id", "month_start"]).copy()
    keys = [df["shift_id"], df["station_id"]]
    # Put every month on a per-day scale so 28-day and 31-day months compare fairly.
    df["minutes_per_day"] = df["crew_minutes"] / df["days_in_month"]
    df["delays_per_day"] = df["crew_delays"] / df["days_in_month"]
    known_minutes = df.groupby(["shift_id", "station_id"])["minutes_per_day"].shift(lag + 1)
    known_delays = df.groupby(["shift_id", "station_id"])["delays_per_day"].shift(lag + 1)

    def trailing(series, window):
        return series.groupby(keys).transform(lambda s: s.rolling(window, min_periods=window).mean())

    for window in WINDOWS:
        df[f"minutes_{window}m"] = trailing(known_minutes, window)
    df["delays_12m"] = trailing(known_delays, 12)
    df["network_3m"] = df.groupby(["month_start", "shift_id"])["minutes_3m"].transform("mean")

    # Average history of the stations one or two stops away.
    near = ((stops > 0) & (stops <= 2)).astype(float)
    near /= near.sum(axis=1, keepdims=True)
    wide = df.pivot(index=["month_start", "shift_id"], columns="station_id", values="minutes_12m")
    wide = wide[station_ids]
    nearby = pd.DataFrame(wide.to_numpy() @ near.T, index=wide.index, columns=station_ids)
    nearby = nearby.rename_axis(columns="station_id").stack().rename("nearby_12m").reset_index()
    df = df.merge(nearby, on=["month_start", "shift_id", "station_id"], how="left")
    df["calendar_month"] = pd.to_datetime(df["month_start"]).dt.month
    return df


def make_models() -> dict:
    log_scale = make_pipeline(FunctionTransformer(np.log1p), StandardScaler())
    linear = make_pipeline(
        ColumnTransformer([
            ("numeric", log_scale, NUMERIC),
            ("category", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
        ]),
        PoissonRegressor(alpha=1e-3, max_iter=500),
    )
    trees = HistGradientBoostingRegressor(
        loss="poisson", learning_rate=0.05, max_iter=150, max_leaf_nodes=15,
        min_samples_leaf=200, l2_regularization=1.0, random_state=7,
    )
    return {"Poisson regression": linear, "Gradient boosting": trees}
