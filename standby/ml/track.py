"""Everything that touches MLflow lives here: experiment runs and the model registry."""
import os
import warnings

from ..config import ROOT

EXPERIMENT, REGISTERED = "long-delays", "standby-long-delay"


def client():
    os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
    os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
    import mlflow  # imported late, so the API image doesn't need it

    mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", f"sqlite:///{ROOT / 'mlflow.db'}"))
    if mlflow.get_experiment_by_name(EXPERIMENT) is None:
        mlflow.create_experiment(EXPERIMENT, artifact_location=os.getenv(
            "MLFLOW_ARTIFACTS", (ROOT / "mlartifacts").as_uri()))
    mlflow.set_experiment(EXPERIMENT)
    return mlflow


def log_run(name: str, params: dict, metrics: dict, tags: dict | None = None) -> None:
    mlflow = client()
    with mlflow.start_run(run_name=name, tags=tags or {}):
        mlflow.log_params(params)
        mlflow.log_metrics({k: v for k, v in metrics.items() if v is not None})


def register(model, card: dict, tags: dict) -> int:
    """Add a promoted model to the registry and point the `champion` alias at it."""
    mlflow = client()
    with mlflow.start_run(run_name=f"champion v{card['version']}", tags=tags), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        mlflow.log_params({**card["recipe"], "trained_through": card["trained_through"]})
        mlflow.log_metrics(card["exam"])
        mlflow.log_dict(card, "card.json")
        info = mlflow.sklearn.log_model(model, name="model", registered_model_name=REGISTERED,
                                        serialization_format="cloudpickle")
    number = info.registered_model_version
    mlflow.MlflowClient().set_registered_model_alias(REGISTERED, "champion", number)
    return int(number)
