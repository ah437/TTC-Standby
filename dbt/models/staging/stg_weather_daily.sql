-- Hourly Open-Meteo readings rolled up to one row per calendar day.
select
    time::timestamp::date                    as weather_date,
    round(avg(temperature_c)::numeric, 1)    as mean_temperature_c,
    round(min(temperature_c)::numeric, 1)    as min_temperature_c,
    round(sum(precipitation_mm)::numeric, 1) as precipitation_mm,
    round(sum(snowfall_cm)::numeric, 1)      as snowfall_cm,
    round(max(wind_kmh)::numeric, 1)         as max_wind_kmh
from {{ source('raw', 'weather_hourly') }}
group by 1
having count(*) = 24
