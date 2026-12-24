import json

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("mlflow", reason="needs requirements-ml.txt")
from fastapi.testclient import TestClient  # noqa: E402

from standby.ml import api, features, lifecycle, pipeline, store  # noqa: E402
from standby.ml.recipes import Recipe, predict, score  # noqa: E402


@pytest.fixture(scope="module")
def data():
    return features.load()


@pytest.fixture(scope="module")
def client():
    with TestClient(api.app) as running:
        yield running


def test_codes_that_give_away_the_ending_are_merged():
    kinds = features.REPORTED_AS
    assert kinds["MUI"] == kinds["MUIR"]          # transported, or refused medical aid
    assert "MUPAA" not in kinds                    # "no trouble found"


def test_recent_rate_only_uses_published_months():
    months = pd.Series(pd.period_range("2024-01", "2024-08", freq="M"))
    quiet = pd.Series([0, 0, 0, 0, 0, 0, 0, 0])
    spike = pd.Series([0, 0, 0, 0, 0, 0, 1, 1])
    before, after = features.recent_rates(months, quiet), features.recent_rates(months, spike)
    assert after["2024-08"] == before["2024-08"] == 0    # July and August aren't published yet
    assert after["2024-09"] == pytest.approx(1 / 3)      # July is


def test_training_never_sees_later_months(data):
    recipe, through = Recipe("logistic", "all history"), pd.Period("2023-12")
    changed = data.copy()
    changed.loc[changed["month"] > through, "long"] = 1
    rows = data[data["month"] == "2024-03"]
    assert np.allclose(predict(recipe.fit(data, through), rows), predict(recipe.fit(changed, through), rows))


def test_an_unknown_code_stops_the_run():
    incidents = pd.DataFrame({"service_date": ["2026-01-05"], "service_hour": [9], "station_id": [1],
                              "delay_code": ["NEW"], "delay_minutes": [20]})
    codes = pd.DataFrame({"delay_code": ["NEW"], "is_crew_addressable": [True]})
    stations = pd.DataFrame({"station_id": [1], "station_name": ["A"], "primary_line": [1], "weekday_usage": [10]})
    with pytest.raises(ValueError, match="NEW"):
        features.build(incidents, codes, stations)


def test_drift_check_raises_an_alarm_when_the_odds_are_wrong(data):
    asof = pd.Period("2025-12")
    model = Recipe("logistic", "all history").fit(data, asof - 3)
    changed = data.copy()
    changed.loc[changed["month"] > asof - 3, "long"] = 0
    changed.loc[changed.index[changed["month"] == asof][:5], "long"] = 1
    assert lifecycle.check(model, asof - 3, data, asof)["alerts"] == []
    assert "too high" in lifecycle.check(model, asof - 3, changed, asof)["alerts"][0]


def test_stability_index_is_zero_until_the_mix_changes():
    before = pd.Series(["a"] * 50 + ["b"] * 50)
    assert lifecycle.population_stability(before, before) == pytest.approx(0)
    assert lifecycle.population_stability(before, pd.Series(["a"] * 95 + ["b"] * 5)) > lifecycle.PSI_LIMIT


def test_a_challenger_that_is_no_better_is_not_promoted(data):
    recipe, asof = Recipe("logistic", "all history"), pd.Period("2025-12")
    champion = pipeline.first_champion(recipe, data, asof - 1)
    kept, record = lifecycle.monthly_step(champion, recipe, data, asof)
    assert not record["promoted"] and kept is champion


def test_live_model_can_be_rebuilt_from_the_committed_data(data):
    """Reproducibility: same data and recipe in, same predictions out."""
    model, card = store.load()
    assert card["data_sha256"] == store.data_fingerprint(), "data changed: run `python -m standby monitor`"
    rebuilt = Recipe(**card["recipe"]).fit(data, pd.Period(card["trained_through"]))
    rows = data[data["month"] > card["trained_through"]]
    assert np.allclose(predict(model, rows), predict(rebuilt, rows), atol=1e-3)


def test_live_model_beats_the_average(data):
    model, card = store.load()
    rows = data[data["month"] > card["trained_through"]]
    ours = score(rows["long"], predict(model, rows))
    average = np.full(len(rows), data.loc[data["month"] <= card["trained_through"], "long"].mean())
    assert ours["auc"] > 0.70
    assert ours["log_loss"] < score(rows["long"], average)["log_loss"]


def test_api_matches_the_model(client, data):
    model, card = store.load()
    body = {"reported_as": "person_on_tracks", "station": "Bloor-Yonge", "started_at": "2026-10-05T17:30:00"}
    reply = client.post("/predict", json=body)
    assert reply.status_code == 200
    row = data[data["station"] == "Bloor-Yonge"].tail(1).assign(
        reported_as="person_on_tracks", service_hour=17, weekend=0, recent_rate=card["recent_rate"])
    assert reply.json()["chance_of_long_delay"] == pytest.approx(predict(model, row)[0], abs=0.001)


def test_api_treats_1am_as_the_night_before(client):
    _, card = store.load()
    row = api.to_row(api.Delay(reported_as="disorderly", station="Kipling",
                               started_at="2026-10-05T01:00:00"), card).iloc[0]   # early Monday
    assert row["service_hour"] == 25 and row["weekend"] == 1


@pytest.mark.parametrize("change", [{"station": "Narnia"}, {"reported_as": "bored"}])
def test_api_rejects_bad_input(client, change):
    body = {"reported_as": "disorderly", "station": "Kipling"} | change
    assert client.post("/predict", json=body).status_code == 422


def test_health_and_card(client):
    assert client.get("/health").json()["status"] == "ok"
    card = client.get("/model").json()
    assert card["version"] == json.loads((store.FOLDER / "card.json").read_text())["version"]
