"""Write the files the dashboard and Power BI read."""
import json
import logging

import pandas as pd

from . import db
from .config import REFERENCE, ROOT

log = logging.getLogger(__name__)

POWERBI_TABLES = {
    "dim_date": "select * from marts.dim_date where date_day >= date '2018-01-01'",
    "dim_station": "select * from marts.dim_station",
    "dim_shift": "select * from marts.dim_shift",
    "dim_delay_code": "select * from marts.dim_delay_code",
    "fct_incident": "select row_number() over (order by service_date, incident_id) as incident_no, "
                    "service_date, shift_id, service_hour, station_id, line, "
                    "delay_code, delay_minutes, gap_minutes from marts.fct_incident "
                    "where service_date >= date '2018-01-01' order by service_date, incident_id",
    "policy_backtest": "select month_start, shift_id, policy, crews, covered_minutes, total_minutes "
                       "from planning.policy_backtest order by 1, 2, 3, 4",
}


def powerbi() -> None:
    folder = ROOT / "powerbi" / "data"
    folder.mkdir(parents=True, exist_ok=True)
    for name, sql in POWERBI_TABLES.items():
        frame = db.read(sql)
        suffix = ".csv.gz" if name == "fct_incident" else ".csv"
        frame.to_csv(folder / f"{name}{suffix}", index=False,
                     compression={"method": "gzip", "mtime": 0} if suffix.endswith("gz") else None)
        log.info("wrote %-16s %7d rows", name, len(frame))


def dashboard() -> dict:
    stations = db.read("select * from marts.dim_station where station_id > 0 order by station_id")
    monthly = db.read("select * from marts.mart_monthly_kpis order by month_start")
    last = pd.to_datetime(monthly["month_start"]).max()
    since = (last - pd.DateOffset(months=11)).date()
    window = f"f.service_date >= date '{since}' and f.service_date < date '{since}' + interval '12 months'"
    joins = ("from marts.fct_incident f join marts.dim_delay_code c using (delay_code) "
             "join marts.dim_shift s using (shift_id) ")
    data = {
        "through": str(last.date()), "since": str(since),
        "stations": stations.round(5).to_dict("records"),
        "lines": pd.read_csv(REFERENCE / "line_stations.csv").groupby("line")["station"].agg(list).to_dict(),
        "shifts": db.read("select * from marts.dim_shift order by shift_id").to_dict("records"),
        "monthly": monthly[["month_start", "delay_minutes", "crew_minutes", "delays",
                            "major_delays"]].astype({"month_start": str}).to_dict("records"),
        "categories": db.read(f"select c.category, count(*) filter (where caused_delay) as delays, "
                              f"sum(delay_minutes) as minutes, bool_or(is_crew_addressable) as crew "
                              f"{joins} where {window} group by 1 order by 3 desc").to_dict("records"),
        "heat": db.read(f"select s.day_type, f.service_hour, sum(delay_minutes) as minutes, "
                        f"count(distinct f.service_date) as days {joins} "
                        f"where {window} and is_crew_addressable group by 1, 2 order by 1, 2").to_dict("records"),
        "scorecard": db.read("select * from marts.mart_station_scorecard order by minutes_rank").to_dict("records"),
        "weights": db.read("select * from planning.station_weights order by 1, 2").round(5).to_dict("records"),
        "plans": db.read("select shift_id, reach_stops, crews, post_ids, expected_share, "
                         "plan_month::text from planning.next_plan order by 1, 2, 3").round(5).to_dict("records"),
        "backtest": db.read("select policy, crews, sum(covered_minutes) / sum(total_minutes) as share "
                            "from planning.policy_backtest group by 1, 2 order by 2, 3 desc")
                      .round(5).to_dict("records"),
        "gaps": db.read("select * from planning.policy_gaps").round(5).to_dict("records"),
        "scores": db.read("select * from planning.forecast_scores").round(5).to_dict("records"),
    }
    text = json.dumps(data, separators=(",", ":"), default=float)
    (ROOT / "dashboard" / "data.js").write_text(f"window.STANDBY={text};\n")
    log.info("wrote dashboard/data.js (%d KB)", len(text) // 1024)
    return data


def run() -> None:
    powerbi()
    dashboard()
