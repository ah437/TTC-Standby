# Data dictionary

```mermaid
erDiagram
    dim_date ||--o{ fct_incident : service_date
    dim_shift ||--o{ fct_incident : shift_id
    dim_station ||--o{ fct_incident : station_id
    dim_delay_code ||--o{ fct_incident : delay_code
    dim_station ||--o{ fct_station_shift_month : station_id
    dim_shift ||--o{ fct_station_shift_month : shift_id
```

## Facts

**`marts.fct_incident`**: one row per logged incident on Lines 1, 2 and 4.

| Column | Meaning |
|---|---|
| `incident_id` | Hash of source file and row, so any figure can be traced back |
| `service_date` | Date of the service day, which starts at 5 a.m. |
| `service_hour` | 5 to 28; 25 means 1 a.m. |
| `station_id` | 0 when the incident is not at a station |
| `location_type` | station, segment, line, facility or unknown |
| `delay_minutes` | Delay to service, zero for most entries |
| `gap_minutes` | Time between trains |

**`marts.fct_station_shift_month`**: one row per station, shift and month, including zeros. `crew_*` columns count only codes a crew could respond to.

## Dimensions

- **`dim_station`**: 70 physical stations. An interchange is one station, because one crew serves both lines.
- **`dim_shift`**: four parts of the day for weekdays and weekends.
- **`dim_delay_code`**: code, description, category and `is_crew_addressable`.
- **`dim_date`**: calendar with daily weather from 2023.

## KPIs

| KPI | Definition |
|---|---|
| Crew minutes | Delay minutes from security, medical, passenger alarm and train cleanliness codes |
| Crew share | Crew minutes ÷ all delay minutes |
| Major delay | A delay of 15 minutes or more |
| Coverage | Crew minutes that began within reach of a post ÷ all crew minutes at stations |
| Minutes per 1,000 riders | Twelve months of crew minutes ÷ typical weekday usage in thousands |
