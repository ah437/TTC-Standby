"""Turn the finished incident table into training rows.

The question: when a delay starts, how likely is it to last 15 minutes or more?
Every feature has to be something a dispatcher would know at that moment.
"""
import numpy as np
import pandas as pd

from ..config import ROOT

DATA = ROOT / "powerbi" / "data"   # written by `python -m standby export`
LONG_MINUTES = 15
FIRST_MONTH = "2018-06"            # earlier months have no recent rate to learn from
RECENT_MONTHS = 3
LAG = 2                            # June's delays are scored with data up to the end of April

# Some TTC codes say how a call ended, such as "Transported" or "Medical Aid Refused".
# Nobody knows that when the delay starts, so codes are grouped by what gets reported first.
REPORTED_AS = {
    "MUI": "ill_on_train", "MUIR": "ill_on_train",
    "MUIS": "ill_in_station", "MUIRS": "ill_in_station",
    "PUMEL": "ill_in_station", "PUMST": "ill_in_station",
    "SUAE": "assault", "SUAP": "assault", "SUROB": "assault", "SUSA": "assault",
    "SUDP": "disorderly", "SUUT": "person_on_tracks", "SUEAS": "station_alarm",
    "SUO": "other_passenger", "MUSAN": "train_needs_cleaning", "MUBIO": "train_needs_cleaning",
}
# "Alarm activated, no trouble found" is itself an outcome, so those rows are left out.
KNOWN_ONLY_AFTERWARDS = {"MUPAA"}

CATEGORICAL = ["reported_as", "station", "line"]
NUMERIC = ["log_riders", "weekend"]
FEATURES = [*CATEGORICAL, *NUMERIC, "service_hour", "recent_rate"]


def recent_rates(months: pd.Series, long: pd.Series) -> pd.Series:
    """Share of delays that ran long lately, using only months already published."""
    counts = long.groupby(months).agg(["sum", "size"])
    counts = counts.reindex(pd.period_range(counts.index.min(), counts.index.max() + LAG, freq="M"), fill_value=0)
    rolling = counts.rolling(RECENT_MONTHS).sum().shift(LAG)
    return rolling["sum"] / rolling["size"]


def logit(share):
    share = np.clip(share, 0.001, 0.999)
    return np.log(share / (1 - share))


def build(incidents: pd.DataFrame, codes: pd.DataFrame, stations: pd.DataFrame) -> pd.DataFrame:
    df = incidents.merge(codes, on="delay_code").merge(stations, on="station_id")
    crew = df["is_crew_addressable"].astype(str).str.lower().isin(["t", "true"])
    df = df[crew & (df["delay_minutes"] > 0) & (df["station_id"] > 0)
            & ~df["delay_code"].isin(KNOWN_ONLY_AFTERWARDS)].copy()
    unknown = sorted(set(df["delay_code"]) - set(REPORTED_AS))
    if unknown:
        raise ValueError(f"new delay codes need a group in REPORTED_AS: {', '.join(unknown)}")
    date = pd.to_datetime(df["service_date"])
    out = pd.DataFrame({
        "month": date.dt.to_period("M"),
        "long": (df["delay_minutes"] >= LONG_MINUTES).astype(int),
        "reported_as": df["delay_code"].map(REPORTED_AS),
        "station": df["station_name"],
        "line": df["primary_line"].astype(int).astype(str),
        "log_riders": np.log(df["weekday_usage"]),
        "weekend": (date.dt.day_of_week >= 5).astype(int),
        "service_hour": df["service_hour"].astype(int),
    }).reset_index(drop=True)
    out["recent_rate"] = logit(out["month"].map(recent_rates(out["month"], out["long"])))
    return out[out["month"] >= FIRST_MONTH].reset_index(drop=True)


def load() -> pd.DataFrame:
    return build(pd.read_csv(DATA / "fct_incident.csv.gz"), pd.read_csv(DATA / "dim_delay_code.csv"),
                 pd.read_csv(DATA / "dim_station.csv"))
