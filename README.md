# Standby

**Where should the TTC position its subway response crews?**

More than four in ten subway delay minutes in Toronto start with a person in trouble: someone ill, a fight, someone at track level, an alarm. A crew waiting nearby can respond. The TTC has tried this before. In 2008 it [posted a paramedic at Bloor-Yonge](https://www.ttc.ca/news/2008/August/TTC-and-Toronto-EMS-Launch-Paramedic-Pilot-Project), then [added Spadina, Union and Eglinton](https://www.ttc.ca/News/2009/March/TTC_and_Toronto_EMS_place_more_paramedics_in_Toronto_subwa.jsp) in 2009.

Standby takes 183,000 incidents logged since 2018, works out the best posts for each shift, and replays 45 months of history to see whether those posts would have been the right ones.

![Placing crews on the subway map](docs/images/planner.gif)

## What I found

| Question | Answer |
|---|---|
| Is it enough to send crews to the busiest stations? | No. With two crews per shift, posts chosen from delay history reach **32.1%** of the delay a crew could respond to. The two busiest stations reach **28.0%**. |
| Does machine learning choose better posts? | Barely. With four crews it gains **0.7 points** over a plain 24-month average, and the 95% interval (0.0 to 1.4) touches zero. I would not run a model for that. |
| Do posts need to move every month? | No. Posts set once each January did as well as posts updated monthly (**50.3%** and **49.8%** with four crews). |
| Does bad weather call for a different plan? | Not for these crews. Snow of 5 cm or more went with about **50% more** equipment and track delays, but no measurable change in the delays a crew responds to. Only 18 such days are in the data. |

![Share of delay reached by each policy](docs/images/backtest.png)

**My recommendation:** set posts once a year from a 24-month average, and start with a pilot. With four crews per shift, about 17,000 of the 34,000 crew-addressable delay minutes logged at stations each year began within two stops of a post.

That is reach, not savings. Nobody knows from this data how much a nearby crew shortens a delay. If it were 10%, the gain would be about 1,700 minutes a year; at 25%, about 4,300. Those two rates are my assumptions, and measuring the real one is the reason for a pilot. It cannot be a quick one: in simulations, a [randomised pilot](docs/pilot-design.md) needed six months to a year to detect even a 30% improvement reliably.

More detail is in [docs/findings.md](docs/findings.md).

## How it works

```mermaid
flowchart LR
    A[Toronto Open Data<br/>subway delay logs] --> C[Python<br/>data contract and<br/>incremental load]
    B[TTC ridership<br/>Open-Meteo weather] --> C
    C --> D[(PostgreSQL<br/>raw)]
    D --> E[dbt<br/>staging, star schema<br/>36 tests]
    E --> F[Forecast and<br/>crew optimiser]
    F --> G[45-month<br/>backtest]
    G --> H[Web dashboard]
    G --> I[Power BI tables<br/>and DAX]
```

1. **Load.** Each file is checked against a recorded checksum and a [data contract](standby/contract.py). Unchanged files are skipped, changed files replace only their own rows, and a failed load leaves the old data in place. Bad rows go to a reject table with a reason, and every attempt is logged.
2. **Clean.** The location field has 2,124 spellings, from `YONGE BD STATION` to `KIPLING STATION - PLAT`. [Rules](standby/stations.py) sort them into 70 stations, segments, yards and whole lines. Only 0.15% cannot be placed.
3. **Model.** dbt builds a star schema and tests it. One test confirms that no incident is lost between the raw files and the fact table.
4. **Plan.** Choosing posts is a *maximum coverage* problem. Integer programming finds the exact best answer, so differences between policies come from their inputs, not the solver.
5. **Backtest.** Each month's plan sees only data that would have been published by then. A [test](tests/test_forecast.py) corrupts the hidden months and checks that the plan does not change.

## Run it

You need Python 3.11 or newer, and Docker for the database.

```bash
git clone <this repository> && cd ttc-standby
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
docker compose up -d
python -m standby all
```

The data is included, so the full run takes a few minutes and needs no accounts. Then open `dashboard/index.html`.

```bash
python -m pytest               # unit and database tests
python analysis/robustness.py  # sensitivity checks, weather model, 2009 posts
python analysis/pilot_design.py  # how long a pilot must run
python -m standby extract      # optional: fetch newer data from the open data portal
```

## Find your way around

| Folder | What is in it |
|---|---|
| [`standby/`](standby) | Pipeline: extract, load, station matching, forecast, optimiser, backtest |
| [`dbt/`](dbt) | Warehouse models and data tests |
| [`analysis/`](analysis) | Tests of the conclusions under other assumptions, and the pilot simulation |
| [`dashboard/`](dashboard) | Interactive dashboard, no server needed |
| [`powerbi/`](powerbi) | Star schema tables, DAX measures and build guide |
| [`docs/`](docs) | [Findings](docs/findings.md), [pilot design](docs/pilot-design.md), [data sources](docs/data-sources.md), [data dictionary](docs/data-dictionary.md), [decisions](docs/decisions.md) |

## Limits

- The log shows where a delay was recorded, not how many riders it held up.
- Reach is counted in stops. Real travel time during a disruption would be longer.
- Which delay codes a crew could respond to is my judgement. The list is in [`delay_codes.csv`](data/reference/delay_codes.csv) and easy to change.
- Priority-one incidents are left out of planning on purpose. They need a different response from the one studied here.

An independent student project. Not affiliated with or endorsed by the TTC. Contains information licensed under the [Open Government Licence – Toronto](https://open.toronto.ca/open-data-licence/). Weather data by [Open-Meteo](https://open-meteo.com/), CC BY 4.0.
