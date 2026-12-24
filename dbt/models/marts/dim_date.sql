-- One row per service date, with weather where it is available (2023 onward).
with days as (
    select generate_series(
        (select min(service_date) from {{ ref('stg_delays') }}),
        (select max(service_date) from {{ ref('stg_delays') }}),
        interval '1 day'
    )::date as date_day
)

select
    d.date_day,
    extract(year from d.date_day)::integer         as year,
    extract(quarter from d.date_day)::integer      as quarter,
    extract(month from d.date_day)::integer        as month,
    date_trunc('month', d.date_day)::date          as month_start,
    trim(to_char(d.date_day, 'Day'))               as day_name,
    extract(isodow from d.date_day)::integer       as day_of_week,
    extract(isodow from d.date_day) >= 6           as is_weekend,
    w.mean_temperature_c,
    w.min_temperature_c,
    w.precipitation_mm,
    w.snowfall_cm,
    w.max_wind_kmh
from days as d
left join {{ ref('stg_weather_daily') }} as w on w.weather_date = d.date_day
