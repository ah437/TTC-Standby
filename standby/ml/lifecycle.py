"""One month in the life of the model: check it, train a challenger, promote only a winner.

The newest three months are always held back. The champion and the challenger both
sit that same exam, and neither has seen any of it during training.
"""
import numpy as np
import pandas as pd

from .features import CATEGORICAL
from .recipes import Recipe, predict, score

EXAM_MONTHS = 3
PSI_LIMIT = 0.2     # common rule of thumb: above 0.2 means the mix has clearly changed
Z_LIMIT = 3.0       # how many standard errors predicted and actual may differ
MIN_GAIN = 0.001    # a challenger has to win by more than a rounding error


def population_stability(expected: pd.Series, actual: pd.Series) -> float:
    """How far a feature's mix has moved. Rare values are pooled so they can't dominate."""
    common = expected.value_counts(normalize=True)
    keep = common[common >= 0.02].index
    a = expected.where(expected.isin(keep), "other").value_counts(normalize=True)
    b = actual.where(actual.isin(keep), "other").value_counts(normalize=True)
    a, b = a.align(b, fill_value=0)
    a, b = a.clip(lower=1e-4), b.clip(lower=1e-4)
    return float(((b - a) * np.log(b / a)).sum())


def hour_band(hours: pd.Series) -> pd.Series:
    return pd.cut(hours, [0, 9, 14, 19, 30], right=False,
                  labels=["morning", "midday", "evening", "night"]).astype(str)


def check(model, trained_through: pd.Period, data: pd.DataFrame, asof: pd.Period) -> dict:
    """Has the model drifted? Looks at the odds it gave and at the delays it was given."""
    exam = data[(data["month"] > asof - EXAM_MONTHS) & (data["month"] <= asof)]
    past = data[(data["month"] <= trained_through) & (data["month"] > trained_through - 24)]
    risk = predict(model, exam)
    metrics = score(exam["long"], risk)
    gap = exam["long"].mean() - risk.mean()
    z = float(gap / np.sqrt((risk * (1 - risk)).sum()) * len(risk))
    drift = {name: population_stability(past[name], exam[name]) for name in CATEGORICAL}
    drift["hour"] = population_stability(hour_band(past["service_hour"]), hour_band(exam["service_hour"]))
    alerts = [f"{name} mix changed (PSI {value:.2f})" for name, value in drift.items() if value > PSI_LIMIT]
    if abs(z) > Z_LIMIT:
        alerts.insert(0, f"odds are too {'high' if z < 0 else 'low'}: expected {risk.mean():.1%} long delays, "
                         f"saw {exam['long'].mean():.1%}")
    return {"asof": str(asof), "exam": metrics, "z": z, "psi": drift, "alerts": alerts}


def monthly_step(champion: dict, recipe: Recipe, data: pd.DataFrame, asof: pd.Period) -> tuple[dict, dict]:
    """Returns the champion to use next and a record of what happened."""
    known = data[data["month"] <= asof]
    record = check(champion["model"], champion["trained_through"], known, asof)
    through = asof - EXAM_MONTHS
    record |= {"version": champion["version"], "promoted": False, "challenger_log_loss": None}
    if through > champion["trained_through"]:
        challenger = recipe.fit(known, through)
        exam = known[known["month"] > through]
        result = score(exam["long"], predict(challenger, exam))
        record["challenger_log_loss"] = result["log_loss"]
        if record["exam"]["log_loss"] - result["log_loss"] > MIN_GAIN:
            record["promoted"] = True
            champion = {"model": challenger, "trained_through": through,
                        "version": champion["version"] + 1, "exam": result}
    return champion, record
