"""Save and load the live model, with a card that says exactly where it came from."""
import hashlib
import json
from pathlib import Path

import joblib
import pandas as pd
import sklearn

from ..config import ROOT
from .features import DATA
from .recipes import Recipe

FOLDER = ROOT / "models" / "long_delay"
SOURCES = ("fct_incident.csv.gz", "dim_delay_code.csv", "dim_station.csv")


def data_fingerprint() -> dict:
    return {name: hashlib.sha256((DATA / name).read_bytes()).hexdigest()[:16] for name in SOURCES}


def save(champion: dict, recipe: Recipe, data: pd.DataFrame, folder: Path = FOLDER) -> dict:
    folder.mkdir(parents=True, exist_ok=True)
    joblib.dump(champion["model"], folder / "model.joblib", compress=3)
    stations = data.sort_values("month").groupby("station")[["line", "log_riders"]].last()
    card = {
        "question": "How likely is this delay to last 15 minutes or more?",
        "version": champion["version"],
        "recipe": {"model": recipe.model, "window": recipe.window},
        "trained_through": str(champion["trained_through"]),
        "data_through": str(data["month"].max()),
        "exam": champion["exam"],
        "scikit_learn": sklearn.__version__,
        "data_sha256": data_fingerprint(),
        # The API needs these to fill in what a caller shouldn't have to know.
        "recent_rate": float(data["recent_rate"].iloc[-1]),
        "stations": {name: {"line": row.line, "log_riders": round(row.log_riders, 6)}
                     for name, row in stations.iterrows()},
    }
    (folder / "card.json").write_text(json.dumps(card, indent=2) + "\n")
    return card


def load(folder: Path = FOLDER):
    card = json.loads((folder / "card.json").read_text())
    if card["scikit_learn"] != sklearn.__version__:
        raise RuntimeError(f"the model was saved with scikit-learn {card['scikit_learn']}, but this is "
                           f"{sklearn.__version__}. Install requirements-ml.txt or retrain.")
    return joblib.load(folder / "model.joblib"), card
