"""Ask the live model about a delay.

    uvicorn standby.ml.api:app      then open http://localhost:8000/docs
"""
import json
import logging
import math
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from . import store
from .features import FEATURES, REPORTED_AS
from .recipes import predict

log = logging.getLogger("uvicorn.error")
TORONTO = ZoneInfo("America/Toronto")
Problem = Literal[tuple(sorted(set(REPORTED_AS.values())))]


class Delay(BaseModel):
    reported_as: Problem = Field(examples=["person_on_tracks"])
    station: str = Field(examples=["Bloor-Yonge"])
    started_at: datetime | None = Field(None, description="Toronto time. Leave it out to mean now.",
                                        examples=["2026-10-05T17:30:00"])


class Answer(BaseModel):
    chance_of_long_delay: float = Field(description="Chance of lasting 15 minutes or more")
    times_the_usual: float = Field(description="Compared with the average delay lately")
    model_version: int


def to_row(delay: Delay, card: dict) -> pd.DataFrame:
    """Build the same features training used, including the subway day that runs past midnight."""
    station = card["stations"].get(delay.station)
    if station is None:
        raise HTTPException(422, f"unknown station: {delay.station!r}. See /stations for the names.")
    when = delay.started_at or datetime.now(TORONTO)
    when = when.astimezone(TORONTO) if when.tzinfo else when
    service_day = when - timedelta(hours=5)
    return pd.DataFrame([{
        "reported_as": delay.reported_as, "station": delay.station, "line": station["line"],
        "log_riders": station["log_riders"], "weekend": int(service_day.weekday() >= 5),
        "service_hour": service_day.hour + 5, "recent_rate": card["recent_rate"],
    }])[FEATURES]


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.model, app.state.card = store.load()
    yield


app = FastAPI(title="Standby", description="Will this subway delay drag on? A student project, not a TTC service.",
              lifespan=lifespan)


@app.get("/health")
def health(request: Request) -> dict:
    return {"status": "ok", "model_version": request.app.state.card["version"]}


@app.get("/model")
def model_card(request: Request) -> dict:
    return {k: v for k, v in request.app.state.card.items() if k != "stations"}


@app.get("/stations")
def stations(request: Request) -> list[str]:
    return sorted(request.app.state.card["stations"])


@app.post("/predict")
def ask(delay: Delay, request: Request) -> Answer:
    card = request.app.state.card
    row = to_row(delay, card)
    risk = float(predict(request.app.state.model, row)[0])
    usual = 1 / (1 + math.exp(-card["recent_rate"]))
    # One line of JSON per answer, so the inputs can be checked for drift later.
    log.info(json.dumps({"event": "prediction", "version": card["version"], "risk": round(risk, 4),
                         **row.iloc[0].to_dict()}, default=str))
    return Answer(chance_of_long_delay=round(risk, 3), times_the_usual=round(risk / usual, 1),
                  model_version=card["version"])
