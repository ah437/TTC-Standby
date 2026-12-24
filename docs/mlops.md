# Keeping the delay model honest

This page covers the machine learning side of Standby: what the model answers, how I picked it, and what happens when the world changes after it goes live.

**The question:** a delay has just started. How likely is it to last 15 minutes or more?

A dispatcher could use that to decide which delays deserve a crew first. It works alongside the crew plan: the plan says where crews wait, and this says which call to worry about.

![The monthly loop: new data, drift check, retrain, exam, promote, live API](images/mlops.png)

## What the model knows

There are 24,734 delays to learn from, between June 2018 and September 2026. Each one is described by what someone would know at the start: what was reported, the station, the line, how busy the station is, the hour, and weekday or weekend. It also gets the **recent rate**, which is how often delays ran long over three recent months that have already been published.

**A trap I nearly fell into.** The TTC's delay codes look perfect for this, and using them directly gave a score (AUC) of 0.81 on 2026. Then I read the code list. `MUI` means "injured or ill customer, *transported*". `MUIR` is the same call, but "*medical aid refused*". Those codes say how the call ended, which nobody knows when it starts. I merged them into plain groups like "ill on train" and left out alarms that turned out to be nothing. The honest score is 0.76.

## How I picked it

I compared five models, each with three lengths of history. Every month of 2024 and 2025 was predicted by a model that had only seen data published by then. All 15 runs are logged in MLflow.

| Model (best history length) | Loss, lower is better | AUC |
|---|---|---|
| Always guess the average | 0.4205 | 0.50 |
| Logistic regression | 0.3796 | 0.72 |
| + station | 0.3790 | 0.72 |
| **+ recent rate (chosen)** | **0.3778** | **0.73** |
| Boosted trees | 0.3766 | 0.73 |

Boosted trees had the lowest loss, but the gap was within one standard error. My rule is to take the simplest model that is about as good as the best, so logistic regression won.

Then I checked the choice on 2026, which played no part in the comparison. AUC was 0.76, and the riskiest fifth of delays held 46% of the long ones.

![Share of 2026 delays that ran long, by predicted risk](images/model-risk.png)

Its odds are still a little high: it expected 11.1% of 2026 delays to run long, and 9.7% did.

## What happens every month

[`refresh.yml`](../.github/workflows/refresh.yml) runs on the 20th, after the new data is loaded and tested:

1. **Drift check.** Two questions about the newest three months. Did the odds match what happened? And has the mix of problems, stations, lines or hours changed? The first uses a z-score and the second uses the population stability index (PSI).
2. **Retrain.** A challenger learns from all but those three months.
3. **Exam.** Both models predict the three months neither has seen.
4. **Promote.** The challenger only takes over if its loss is lower by more than 0.001. Otherwise the current model stays.
5. **Review.** The result goes into a pull request with a short report. Nothing goes live until a person merges it.

I replayed this for every month of 2026. The challenger won once, in June, so the live model is version 2. That is the month shown in the GIF on the front page.

### Retraining wasn't enough

Long delays became less common in 2026. Without the recent rate, the alarm went off five months in a row, and retraining didn't stop it. One extra month barely moves a model that has years of history behind it.

![Expected and actual share of long delays, with and without the recent rate](images/model-drift.png)

Telling the model how things have been going lately worked better. With it, the alarm never went off.

## Tracking and versions

- **MLflow** keeps every run's settings and scores, plus a registry where the live model has the `champion` label. Run `mlflow ui --backend-store-uri sqlite:///mlflow.db` to look around.
- **[`models/long_delay/card.json`](../models/long_delay/card.json)** travels with the model. It records the version, training period, exam scores, scikit-learn version and a checksum of the data.
- **A test rebuilds the live model** from the committed data and checks that the predictions match, so it can always be reproduced.

## The API

```bash
curl localhost:8000/predict -H "Content-Type: application/json" \
  -d '{"reported_as": "person_on_tracks", "station": "Bloor-Yonge", "started_at": "2026-10-05T17:30:00"}'
```

```json
{"chance_of_long_delay": 0.132, "times_the_usual": 1.5, "model_version": 2}
```

| Address | What it does |
|---|---|
| `POST /predict` | Risk for one delay. Unknown stations and problems are rejected |
| `GET /model` | The model card |
| `GET /stations` | Station names it accepts |
| `GET /health` | Used by Docker and Kubernetes to see if it's ready |
| `GET /docs` | A page where you can try it |

Every push runs [`ml.yml`](../.github/workflows/ml.yml). It tests the model, trains everything again, builds the Docker image, starts a small Kubernetes cluster, deploys two copies and asks one a question. Images that pass on `main` are published to GitHub's container registry.

## What isn't here

- **It isn't running on a public server.** The deployment is tested on a temporary cluster in GitHub Actions, then thrown away. The TTC doesn't publish a live feed of these incidents, so there would be nothing to send it.
- **The TTC's own dispatch data would be better.** I grouped codes after the fact. A dispatcher's first guess can be wrong, so live results would probably be a bit worse.
- **It can't say whether sending a crew helps.** The [pilot design](pilot-design.md) covers that.

The tools I left out, and why, are in [decisions](decisions.md).
