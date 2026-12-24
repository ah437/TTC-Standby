<p align="center">
  <img src="assets/arrival.gif" width="100%" alt="A subway train pulls into Standby station, opens its doors and leaves. The platform sign reads: Where should help wait?">
</p>

# Standby

**If the TTC had a few response crews to place in the subway, which stations should they wait at?**

Hi, I'm a Business Technology Management student at Toronto Metropolitan University. I built Standby to answer that question using 183,487 real subway incidents.

- **The problem:** more than 4 in 10 delay minutes start with a person in trouble, like someone ill, a fight, or someone at track level. A crew nearby could help, but you can't put one at every station.
- **What I found:** past delays tell you where to put crews better than ridership does. With two crews, that means 32% of those delay minutes start near a crew, compared with 28% at the two busiest stations.
- **The surprise:** machine learning barely beat a simple 24-month average, so I recommend the average.

**Built with** Python, SQL, R, PostgreSQL, dbt, Snowflake and JavaScript.

![Placing crews on the subway map and watching the score change](docs/images/planner.gif)

*The dashboard. Tap stations to place crews and see how your plan compares with the best one.*

<img src="assets/dividers/findings.png" width="100%" alt="">

## What I found

### Going where the crowds are isn't enough

I replayed 45 months of history. Each month, every plan picked its stations using only data that would have been out by then. Then I checked what really happened.

![Share of delay minutes that started near a crew, for each way of planning](docs/images/backtest.png)

Rosedale shows why. It ranks 68th out of 70 stations for riders, but 17th for delays a crew could help with.

### Crews can stay put for a year

Moving crews around every month did no better than choosing stations once each January. That's good news, because a fixed plan is much easier to staff.

### You can sort of tell which delays will drag on

I used R to ask whether the time, place and type of problem can flag a long delay early. Partly, yes. The riskiest fifth of delays included 40% of the ones that lasted 15 minutes or more.

![Predicted and actual share of long delays, by risk group](r/figures/long_delay_risk.png)

The model guessed too high in 2026, when long delays were less common than before. I'd use it to rank delays, not to quote exact odds.

### Snow is a different problem

Days with 5 cm of snow or more had about 50% more equipment and track delays, but no clear change in the delays crews handle. I got the same answer in Python and in R. There were only 18 of those days, so I wouldn't lean on it too hard.

### What I can't tell you

Being close to a delay isn't the same as fixing it. This data can't show how much time a crew would save, so I worked out [what a fair trial would take](docs/pilot-design.md). The answer is six months to a year. A quick three-month test would probably miss even a 30% improvement.

All the numbers are in [the full findings](docs/findings.md).

<img src="assets/dividers/how.png" width="100%" alt="">

## How it works

![Diagram drawn like a transit map. City data goes through Python into PostgreSQL and dbt, then splits into three lines: R, the planner and dashboard, and Snowflake with Power BI](docs/images/architecture.png)

| Tool | What it does here |
|---|---|
| **Python** | Checks and loads the data, picks crew stations and runs the backtest |
| **PostgreSQL and dbt** | Turn messy logs into clean tables, with 36 checks on every run |
| **R** | Explores the data, double-checks the snow result and predicts long delays. [More](r) |
| **Snowflake** | Copies the finished tables to the cloud, so reports don't depend on my laptop. [More](snowflake) |
| **JavaScript** | Runs the interactive dashboard |

The messiest part was the station names. The TTC log has 2,124 ways of writing a location, like `YONGE BD STATION` or `KIPLING STATION - PLAT`. [My rules](standby/stations.py) match them to 70 real stations, and only 0.15% are left over.

**Where things stand:** the Snowflake code is tested on a local stand-in, not a live account yet. The Power BI tables and formulas are ready, but the report isn't built yet.

<img src="assets/dividers/run.png" width="100%" alt="">

## Run it yourself

You need Python 3.11 or newer, and Docker for the database. The data is included.

```bash
git clone https://github.com/ah437/ttc-standby.git
cd ttc-standby
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

docker compose up -d               # starts PostgreSQL
python -m standby all              # takes a few minutes
```

Then open `dashboard/index.html` in your browser.

<details>
<summary>More commands</summary>

```bash
python -m pytest                   # tests
python -m standby publish-local    # the Snowflake steps, no account needed
python -m standby extract          # get newer data from the City
python analysis/robustness.py      # do the results hold up under other assumptions?
python analysis/pilot_design.py    # how long would a trial need to run?

# R 4.1 or newer, with dplyr, ggplot2, mgcv and MASS
Rscript r/01_explore.R
Rscript r/02_check_weather.R
Rscript r/03_long_delays.R
```

</details>

<details>
<summary>What's in each folder</summary>

| Folder | What's inside |
|---|---|
| `standby/` | The Python pipeline |
| `dbt/` | SQL models and data checks |
| `r/` | R scripts and their charts |
| `snowflake/` | Snowflake setup, loading and analysis |
| `analysis/` | Extra checks on the results |
| `dashboard/` | The interactive dashboard |
| `powerbi/` | Tables, formulas and a guide for a Power BI report |
| `docs/` | [Findings](docs/findings.md), [pilot design](docs/pilot-design.md), [data sources](docs/data-sources.md), [data dictionary](docs/data-dictionary.md) and [decisions](docs/decisions.md) |
| `tests/` | Automated tests |

</details>

<img src="assets/dividers/learned.png" width="100%" alt="">

## What I learned

- **Try the simple answer first.** Machine learning looked good until I compared it with a longer average. Without that check, I would have recommended a model nobody needs.
- **Cleaning is most of the work.** One station can be spelled dozens of ways, and an incident at 1 a.m. belongs to the night before.
- **One bad day can fool you.** A single 180-minute incident pushed Rosedale up my rankings, so I now compare stations by how many delays they have, not just minutes.
- **Saying "I don't know" is useful.** The pilot plan came from admitting what the data can't show.

---

This is an independent student project. It isn't connected to or endorsed by the TTC, and the artwork is original. It contains information licensed under the [Open Government Licence – Toronto](https://open.toronto.ca/open-data-licence/). Weather data is from [Open-Meteo](https://open-meteo.com/) (CC BY 4.0).
