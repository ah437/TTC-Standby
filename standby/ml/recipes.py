"""The candidate models. A recipe is a model plus how much history it learns from."""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, SplineTransformer, StandardScaler

from .features import CATEGORICAL, FEATURES, NUMERIC


def always_average():
    return DummyClassifier(strategy="prior")


def logistic(categories, numbers):
    return Pipeline([
        ("prepare", ColumnTransformer([
            ("category", OneHotEncoder(handle_unknown="ignore", min_frequency=50), categories),
            ("number", StandardScaler(), numbers),
            # A curve through the day, so risk can rise and fall without fixed cut-offs.
            ("hour", SplineTransformer(n_knots=6, degree=3, extrapolation="constant"), ["service_hour"]),
        ])),
        ("model", LogisticRegression(max_iter=3000)),
    ])


def boosted_trees():
    return Pipeline([
        ("prepare", ColumnTransformer([
            ("category", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1), CATEGORICAL),
            ("number", "passthrough", [*NUMERIC, "service_hour", "recent_rate"]),
        ])),
        ("model", HistGradientBoostingClassifier(learning_rate=0.05, max_iter=150, max_leaf_nodes=8,
                                                 min_samples_leaf=100, l2_regularization=1.0, random_state=7)),
    ])


MODELS = {
    "always the average": always_average,
    "logistic": lambda: logistic(["reported_as", "line"], NUMERIC),
    "logistic + station": lambda: logistic(CATEGORICAL, NUMERIC),
    "logistic + station + recent rate": lambda: logistic(CATEGORICAL, [*NUMERIC, "recent_rate"]),
    "boosted trees": boosted_trees,
}
WINDOWS = {"all history": None, "last 48 months": 48, "last 24 months": 24}


@dataclass(frozen=True)
class Recipe:
    model: str
    window: str

    def fit(self, data: pd.DataFrame, through: pd.Period):
        """Train on months up to and including `through`."""
        rows = data[data["month"] <= through]
        if WINDOWS[self.window]:
            rows = rows[rows["month"] > through - WINDOWS[self.window]]
        return MODELS[self.model]().fit(rows[FEATURES], rows["long"])


def predict(model, rows: pd.DataFrame) -> np.ndarray:
    return model.predict_proba(rows[FEATURES])[:, 1]


def score(actual, risk) -> dict:
    """Log loss picks the winner because it rewards honest odds as well as good ranking."""
    actual, risk = np.asarray(actual), np.asarray(risk)
    top = np.argsort(-risk, kind="stable")[: len(risk) // 5]
    return {
        "log_loss": float(log_loss(actual, risk, labels=[0, 1])),
        "auc": float(roc_auc_score(actual, risk)),
        "brier": float(brier_score_loss(actual, risk)),
        "predicted_share": float(risk.mean()),
        "actual_share": float(actual.mean()),
        "top_fifth_catches": float(actual[top].sum() / actual.sum()),
        "delays": int(len(actual)),
    }
