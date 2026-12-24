"""How long would a pilot have to run to show whether crews shorten delays?

Design: on each weekday, a coin flip decides whether crews are on post for the
afternoon peak at the two recommended stations. Days with a crew are compared
with days without one, so weather, crowding and trends balance out.

The simulation draws whole days from the real log, shortens delays on crew days
by an assumed amount, and counts how often the pilot would detect the change.

    python analysis/pilot_design.py      writes analysis/pilot_design.json
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from standby import db  # noqa: E402
from standby.backtest import load_inputs  # noqa: E402
from standby.config import REACH_STOPS  # noqa: E402

POSTS = ("Bloor-Yonge", "Eglinton")
SHIFT_ID = 3                     # weekday afternoon peak
SINCE = "2024-10-01"
WEEKS = (13, 26, 52, 104)
EFFECTS = (0.0, 0.10, 0.20, 0.30, 0.40)
CRITICAL = 1.96                  # two-sided test at 5%


def ratio_test(minutes: np.ndarray, delays: np.ndarray, crew: np.ndarray) -> np.ndarray:
    """z-score for the difference in average delay length, one row per simulated pilot.

    Delays on one day share conditions, so the day is the unit of analysis. The
    standard error is the usual linearised one for a ratio of two totals.
    """
    means, variances = [], []
    for arm in (crew, ~crew):
        days = arm.sum(axis=1)
        total = np.maximum((delays * arm).sum(axis=1), 1)
        mean = (minutes * arm).sum(axis=1) / total
        residual = (minutes - mean[:, None] * delays) * arm
        means.append(mean)
        variances.append(days / np.maximum(days - 1, 1) * (residual ** 2).sum(axis=1) / total ** 2)
    return (means[0] - means[1]) / np.sqrt(variances[0] + variances[1])


def power(minutes, delays, days: int, effect: float, runs: int = 4000, seed: int = 7) -> float:
    """Share of simulated pilots that find a statistically clear change."""
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(minutes), size=(runs, days))
    crew = rng.random((runs, days)) < 0.5
    observed = minutes[pick] * np.where(crew, 1 - effect, 1.0)
    return float((np.abs(ratio_test(observed, delays[pick], crew)) > CRITICAL).mean())


def daily_totals() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Delays and minutes per weekday within reach of the posts, zero days included."""
    stations, _, stops = load_inputs()
    names = stations["station_name"].tolist()
    near = (stops[:, [names.index(p) for p in POSTS]] <= REACH_STOPS).any(axis=1)
    ids = ", ".join(str(i) for i in stations["station_id"][near])
    days = db.read(f"""
        select d.date_day,
               count(f.incident_no) as delays,
               coalesce(sum(f.delay_minutes), 0) as minutes,
               -- least() ignores nulls, so without the filter an empty day would count as 30
               coalesce(sum(least(f.delay_minutes, 30)) filter (where f.incident_no is not null), 0) as capped
        from marts.dim_date d
        left join (
            select incident_id as incident_no, service_date, delay_minutes
            from marts.fct_incident join marts.dim_delay_code using (delay_code)
            where is_crew_addressable and caused_delay and shift_id = {SHIFT_ID}
              and station_id in ({ids})
        ) f on f.service_date = d.date_day
        where not d.is_weekend and d.date_day >= date '{SINCE}'
        group by 1 order by 1""")
    if (days["capped"] > days["minutes"]).any():
        raise ValueError("capped minutes can never exceed actual minutes")
    return tuple(days[c].to_numpy(float) for c in ("delays", "minutes", "capped"))


def main() -> None:
    delays, minutes, capped = daily_totals()
    out = {"posts": POSTS, "weekdays": len(delays), "delays_per_day": delays.mean(),
           "mean_delay": minutes.sum() / delays.sum(), "mean_delay_capped": capped.sum() / delays.sum(),
           "power": {}}
    for label, outcome in (("all minutes", minutes), ("capped at 30 minutes", capped)):
        out["power"][label] = {
            f"{weeks} weeks": {f"{e:.0%}": round(power(outcome, delays, weeks * 5, e), 3) for e in EFFECTS}
            for weeks in WEEKS}
    path = Path(__file__).with_name("pilot_design.json")
    path.write_text(json.dumps(out, indent=2, default=float) + "\n")
    print(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main()
