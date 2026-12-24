"""The two jobs you can run:

    python -m standby train      compare recipes, pick one, replay the monthly routine
    python -m standby monitor    the routine for the newest month: check, challenge, maybe promote
"""
import json
import logging

import numpy as np
import pandas as pd

from . import charts, store, track
from .features import LAG, load
from .lifecycle import EXAM_MONTHS, monthly_step
from .recipes import MODELS, WINDOWS, Recipe, predict, score

log = logging.getLogger(__name__)
CHOOSE = ("2024-01", "2025-12")    # months used to pick a recipe
CONFIRM = "2026-01"                # from here on, months are only used to check the choice
RESULTS = store.FOLDER / "results.json"
HISTORY = store.FOLDER / "history.json"


def walk_forward(recipe: Recipe, data: pd.DataFrame, first, last) -> pd.DataFrame:
    """Refit every month on what was published by then, then predict that month."""
    out = []
    for month in pd.period_range(first, last, freq="M"):
        rows = data[data["month"] == month]
        risk = predict(recipe.fit(data, month - LAG), rows)
        out.append(pd.DataFrame({"month": month, "long": rows["long"], "risk": risk}))
    return pd.concat(out)


def losses(frame: pd.DataFrame) -> np.ndarray:
    risk = frame["risk"].clip(1e-6, 1 - 1e-6)
    return -(frame["long"] * np.log(risk) + (1 - frame["long"]) * np.log(1 - risk)).to_numpy()


def choose(runs: dict[Recipe, pd.DataFrame]) -> Recipe:
    """Take the simplest recipe that is about as good as the best one.

    "About as good" means its loss is within one standard error of the best. Recipes
    are listed from simplest to most complex.
    """
    best = min(runs, key=lambda recipe: losses(runs[recipe]).mean())
    for model in MODELS:
        recipe = min((r for r in runs if r.model == model), key=lambda r: losses(runs[r]).mean())
        extra = losses(runs[recipe]) - losses(runs[best])
        if extra.mean() <= extra.std(ddof=1) / np.sqrt(len(extra)):
            return recipe
    return best


def first_champion(recipe: Recipe, data: pd.DataFrame, asof: pd.Period) -> dict:
    through = asof - EXAM_MONTHS
    model = recipe.fit(data, through)
    exam = data[(data["month"] > through) & (data["month"] <= asof)]
    return {"model": model, "trained_through": through, "version": 1,
            "exam": score(exam["long"], predict(model, exam))}


def replay(recipe: Recipe, data: pd.DataFrame, start: str = CONFIRM) -> tuple[dict, list[dict]]:
    """Run the monthly routine for every month since `start`, as if it had been live."""
    champion = first_champion(recipe, data, pd.Period(start) - 1)
    records = []
    for month in pd.period_range(start, data["month"].max(), freq="M"):
        champion, record = monthly_step(champion, recipe, data, month)
        records.append(record)
    return champion, records


def train() -> None:
    data = load()
    log.info("%d delays, %s to %s", len(data), data["month"].min(), data["month"].max())
    runs, table = {}, []
    for model in MODELS:
        for window in WINDOWS:
            recipe = Recipe(model, window)
            runs[recipe] = walk_forward(recipe, data, *CHOOSE)
            metrics = score(runs[recipe]["long"], runs[recipe]["risk"])
            track.log_run(f"{model}, {window}", {"model": model, "window": window}, metrics,
                          {"stage": "choose", "months": " to ".join(CHOOSE)})
            table.append({"model": model, "window": window, **metrics})
    chosen = choose(runs)
    log.info("chose %s on %s", chosen.model, chosen.window)

    confirm = walk_forward(chosen, data, CONFIRM, data["month"].max())
    fifth = pd.qcut(confirm["risk"].rank(method="first"), 5, labels=False)
    groups = confirm.groupby(fifth).agg(expected=("risk", "mean"), actual=("long", "mean"), delays=("long", "size"))
    without = Recipe("logistic + station", chosen.window)
    champion, records = replay(chosen, data)
    results = {
        "chosen": {"model": chosen.model, "window": chosen.window},
        "candidates": sorted(table, key=lambda row: row["log_loss"]),
        "confirm_2026": score(confirm["long"], confirm["risk"]),
        "confirm_groups": groups.to_dict("records"),
        "replay_without_recent_rate": replay(without, data)[1],
    }
    track.log_run("check on 2026", vars(chosen), results["confirm_2026"], {"stage": "confirm"})
    card = store.save(champion, chosen, data)
    number = track.register(champion["model"], card, {"stage": "champion"})
    RESULTS.write_text(json.dumps(results, indent=2) + "\n")
    HISTORY.write_text(json.dumps(records, indent=2) + "\n")
    charts.draw(results, records)
    log.info("champion v%d saved (registry version %d): %s", card["version"], number,
             {k: round(v, 3) for k, v in card["exam"].items()})


def monitor() -> None:
    data = load()
    model, card = store.load()
    history = json.loads(HISTORY.read_text())
    asof = data["month"].max()
    if any(row["asof"] == str(asof) for row in history):
        log.info("%s is already checked, nothing new to do", asof)
        return
    recipe = Recipe(**card["recipe"])
    champion = {"model": model, "trained_through": pd.Period(card["trained_through"]),
                "version": card["version"], "exam": card["exam"]}
    champion, record = monthly_step(champion, recipe, data, asof)
    track.log_run(f"monitor {asof}", {"asof": str(asof), "version": record["version"]},
                  {**record["exam"], "z": record["z"], **{f"psi_{k}": v for k, v in record["psi"].items()}},
                  {"stage": "monitor", "alerts": "; ".join(record["alerts"]) or "none"})
    history.append(record)
    HISTORY.write_text(json.dumps(history, indent=2) + "\n")
    # Saved even without a promotion: the card carries the recent rate the API uses.
    new_card = store.save(champion, recipe, data)
    if record["promoted"]:
        track.register(champion["model"], new_card, {"stage": "champion"})
    log.info("%s: %s. %s", asof, "; ".join(record["alerts"]) or "no alerts",
             f"v{champion['version']} promoted" if record["promoted"] else f"v{champion['version']} stays")


def report() -> None:
    """A short summary of the newest check, used as the text of the monthly pull request."""
    row = json.loads(HISTORY.read_text())[-1]
    exam = row["exam"]
    alerts = "\n".join(f"- {alert}" for alert in row["alerts"]) or "- None"
    verdict = "A challenger won and is now live." if row["promoted"] else "The current model stays."
    print(f"""New open data through {row["asof"]}. Please look over the changes before merging.

**Delay model, newest {EXAM_MONTHS} months**

| | Expected | Actual |
|---|---|---|
| Delays lasting 15+ minutes | {exam["predicted_share"]:.1%} | {exam["actual_share"]:.1%} |

Ranking score (AUC): {exam["auc"]:.2f}. {verdict}

Alerts:
{alerts}""")
