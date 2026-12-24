# Power BI kit

This folder has what you need to build the report: clean tables, tested definitions and the answers to check against. It does not include a `.pbix` file, because that can only be made in Power BI Desktop.

## 1. Load the tables

Import every file in `powerbi/data`. Unzip `fct_incident.csv.gz` first. To use the database instead, choose **Get data > PostgreSQL**, server `localhost`, database `standby`, and select the `marts` tables. If you have published to [Snowflake](../snowflake), you can connect to the `ANALYTICS` schema there.

Set `service_date`, `date_day` and `month_start` to Date. Mark `dim_date` as the date table on `date_day`.

## 2. Create the relationships

All are one-to-many with single-direction filtering.

| From | To |
|---|---|
| `dim_date[date_day]` | `fct_incident[service_date]` |
| `dim_station[station_id]` | `fct_incident[station_id]` |
| `dim_shift[shift_id]` | `fct_incident[shift_id]` |
| `dim_delay_code[delay_code]` | `fct_incident[delay_code]` |
| `dim_shift[shift_id]` | `policy_backtest[shift_id]` |

## 3. Add the measures

Copy each block from [`measures.dax`](measures.dax) into a new measure.

## 4. Check your numbers

Filter `dim_date[date_day]` to 1 October 2025 through 30 September 2026. These values come from SQL:

| Measure | Expected |
|---|---:|
| Incidents | 28,626 |
| Delays | 9,831 |
| Delay Minutes | 73,669 |
| Crew Minutes | 32,082 |
| Crew Share | 43.55% |
| Major Delays | 750 |
| Delay Minutes PY | 71,865 |
| Station Rank by Crew Minutes, Rosedale | 11 |
| Crew Minutes per 1000 Riders, Rosedale | 145.6 |

With no date filter, Policy Coverage for "24-month history" and four crews is 49.8%.

## 5. Suggested pages

1. **Summary.** Cards for Delay Minutes, YoY %, Crew Share and Major Delays. Line chart of Delay Minutes 12M Avg.
2. **Where and when.** Map of stations sized by Crew Minutes. Matrix of `dim_shift` by station with colour scale.
3. **Causes.** Bar chart of Delay Minutes by category, with drill-through to incidents.
4. **Did the plan work?** Policy Coverage by policy, with a crew-count slicer and Gain over Busiest Stations.
