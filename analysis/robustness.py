"""Does the conclusion survive different assumptions?

Run after `python -m standby backtest`:   python analysis/robustness.py
Writes analysis/robustness.json.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from standby import db  # noqa: E402
from standby.backtest import BUSIEST, HISTORY, LONG_HISTORY, load_inputs, paired_interval, replay  # noqa: E402
from standby.planner import choose_posts, coverage  # noqa: E402

RENAME = {"history_12m": HISTORY, "history_24m": LONG_HISTORY,
          "poisson_regression": "Poisson regression", "gradient_boosting": "Gradient boosting"}


def share(results: pd.DataFrame) -> dict:
    g = results.groupby(["policy", "crews"])[["covered_minutes", "total_minutes"]].sum()
    s = (g["covered_minutes"] / g["total_minutes"]).round(4)
    return {f"{p} | {k}": float(v) for (p, k), v in s.items()}


def assumptions(pred, stations, stops) -> dict:
    """Repeat the backtest with a different reach and with other ways of counting delay."""
    out = {}
    for label, reach, target in (("reach 1 stop", 1, "crew_minutes"),
                                 ("reach 3 stops", 3, "crew_minutes"),
                                 ("count delays, not minutes", 2, "crew_delays"),
                                 ("cap each delay at 30 minutes", 2, "capped_minutes")):
        res = replay(pred, stations, stops, reach_stops=reach, crews_range=(2, 4), target=target)
        out[label] = {"share": share(res), "gaps": [
            paired_interval(res, a, b, k) for k in (2, 4)
            for a, b in ((LONG_HISTORY, BUSIEST), ("Gradient boosting", LONG_HISTORY))]}
    return out


def historic_posts(grid, stations, stops) -> dict:
    """Score the paramedic posts announced in March 2009 against today's delays.

    Mornings: Bloor-Yonge and Spadina. Afternoons: Union and Eglinton. The 2009
    programme answered medical calls only, so it is scored on medical delays too.
    """
    names = stations["station_name"].tolist()
    reach = stops <= 2
    out = {}
    for shift, label, posts in ((1, "weekday AM peak", ["Bloor-Yonge", "Spadina"]),
                                (3, "weekday PM peak", ["Union", "Eglinton"])):
        block = grid[(grid["shift_id"] == shift) & (grid["month_start"] >= "2023-01-01")]
        actual = block.groupby("station_id")["crew_minutes"].sum().sort_index().to_numpy(float)
        old = np.array([names.index(p) for p in posts])
        best = choose_posts(actual, reach, 2)
        out[label] = {"posts_2009": posts,
                      "share_2009": coverage(actual, reach, old) / actual.sum(),
                      "best_posts": [names[i] for i in best],
                      "share_best": coverage(actual, reach, best) / actual.sum()}
    return out


def yearly_posts(pred, stations, stops) -> dict:
    """What is lost by setting posts once a year instead of every month?"""
    reach = stops <= 2
    monthly = fixed = total = 0.0
    for _, shift_block in pred.groupby("shift_id"):
        for _, year_block in shift_block.groupby(shift_block["month_start"].dt.year):
            january = None
            for _, block in year_block.groupby("month_start"):
                block = block.sort_values("station_id")
                actual = block["crew_minutes"].to_numpy(float)
                now = choose_posts(block[LONG_HISTORY].to_numpy(), reach, 4)
                january = now if january is None else january
                monthly += coverage(actual, reach, now)
                fixed += coverage(actual, reach, january)
                total += actual.sum()
    return {"replanned_monthly": monthly / total, "set_each_january": fixed / total, "crews": 4}


def weather() -> dict:
    """Negative binomial model of daily crew-addressable delay counts on weather."""
    days = db.read("""
        select d.date_day, d.year, d.month, d.day_of_week, d.min_temperature_c,
               d.precipitation_mm, d.snowfall_cm,
               count(*) filter (where c.is_crew_addressable and f.caused_delay) as crew_delays,
               count(*) filter (where not c.is_crew_addressable and f.caused_delay) as other_delays
        from marts.dim_date d
        join marts.fct_incident f on f.service_date = d.date_day
        join marts.dim_delay_code c using (delay_code)
        where d.mean_temperature_c is not null
        group by 1, 2, 3, 4, 5, 6, 7""")
    days["snow_5cm"] = (days["snowfall_cm"] >= 5).astype(int)
    days["very_cold"] = (days["min_temperature_c"] <= -15).astype(int)
    days["heavy_rain"] = ((days["precipitation_mm"] >= 15) & (days["snowfall_cm"] < 1)).astype(int)
    out = {"days": len(days), "event_days": {k: int(days[k].sum()) for k in
                                             ("snow_5cm", "very_cold", "heavy_rain")}}
    for outcome in ("crew_delays", "other_delays"):
        model = smf.negativebinomial(
            f"{outcome} ~ snow_5cm + very_cold + heavy_rain + C(day_of_week) + C(month) + C(year)",
            data=days).fit(disp=False, maxiter=200, cov_type="HAC", cov_kwds={"maxlags": 7})
        ci = model.conf_int()
        out[outcome] = {k: {"ratio": float(np.exp(model.params[k])),
                            "low": float(np.exp(ci.loc[k, 0])), "high": float(np.exp(ci.loc[k, 1])),
                            "p": float(model.pvalues[k])}
                        for k in ("snow_5cm", "very_cold", "heavy_rain")}
        assert model.mle_retvals["converged"], outcome
    return out


def main() -> None:
    stations, grid, stops = load_inputs()
    capped = db.read("""
        select date_trunc('month', service_date)::date as month_start, shift_id, station_id,
               sum(least(delay_minutes, 30))::float as capped_minutes
        from marts.fct_incident join marts.dim_delay_code using (delay_code)
        where is_crew_addressable and station_id > 0 group by 1, 2, 3""")
    capped["month_start"] = pd.to_datetime(capped["month_start"])
    pred = db.read("select * from planning.forecasts").rename(columns=RENAME)
    pred["month_start"] = pd.to_datetime(pred["month_start"])
    keys = ["month_start", "shift_id", "station_id"]
    pred = pred.merge(grid[[*keys, "crew_minutes", "crew_delays"]], on=keys)
    pred = pred.merge(capped, on=keys, how="left").fillna({"capped_minutes": 0})
    out = {"assumptions": assumptions(pred, stations, stops),
           "posts_2009": historic_posts(grid, stations, stops),
           "replanning": yearly_posts(pred, stations, stops),
           "weather": weather()}
    path = Path(__file__).with_name("robustness.json")
    path.write_text(json.dumps(out, indent=2, default=float) + "\n")
    print(json.dumps(out, indent=1, default=lambda x: round(float(x), 4)))


if __name__ == "__main__":
    main()
