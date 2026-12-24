-- Questions answered in Snowflake. standby/publish.py runs each one and saves the results
-- to snowflake/results/<name>.csv.

-- name: stations_getting_worse
-- Which stations lost the most ground in the latest 12 months?
-- Each delay counts for 30 minutes at most, so one freak incident cannot decide the ranking.
with periods as (
    select
        station_name,
        sum(iff(service_date >= '2025-10-01', least(delay_minutes, 30), 0)) as minutes_now,
        sum(iff(service_date <  '2025-10-01', least(delay_minutes, 30), 0)) as minutes_before
    from analytics.incidents
    where is_crew_addressable and station_id > 0
      and service_date between '2024-10-01' and '2026-09-30'
    group by station_name
)
select
    station_name, minutes_before, minutes_now,
    minutes_now - minutes_before as change,
    row_number() over (order by minutes_now - minutes_before desc, station_name) as rank_worse
from periods
qualify rank_worse <= 8
order by rank_worse;

-- name: worst_days_share
-- Is the problem a few terrible days, or steady trouble? Days split into ten equal groups.
with days as (
    select service_date, sum(iff(is_crew_addressable, delay_minutes, 0)) as minutes
    from analytics.incidents
    where station_id > 0 and service_date between '2025-10-01' and '2026-09-30'
    group by service_date
),
ranked as (
    select minutes, ntile(10) over (order by minutes desc, service_date) as day_group from days
)
select day_group, count(*) as days, round(avg(minutes), 1) as average_minutes,
       round(100 * sum(minutes) / sum(sum(minutes)) over (), 1) as percent_of_minutes
from ranked
group by day_group
order by day_group;

-- name: repeat_trouble
-- How often does a station have another crew delay within two hours of the last one?
with delays as (
    select
        station_name, service_date, service_hour,
        lag(service_hour) over (
            partition by station_name, service_date order by service_hour, incident_id) as previous_hour
    from analytics.incidents
    where is_crew_addressable and delay_minutes > 0 and station_id > 0
      and service_date between '2025-10-01' and '2026-09-30'
)
select
    station_name,
    count(*) as delays,
    count_if(service_hour - previous_hour <= 2) as repeats,
    round(100 * count_if(service_hour - previous_hour <= 2) / count(*), 1) as percent_repeats
from delays
group by station_name
having count(*) >= 50
qualify row_number() over (order by percent_repeats desc, station_name) <= 8
order by percent_repeats desc, station_name;
