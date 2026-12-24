-- Stations ranked over the latest 12 months, against the 12 months before.
with latest as (
    select max(month_start) as last_month from {{ ref('fct_station_shift_month') }}
),

windowed as (
    select
        f.station_id,
        case when f.month_start > l.last_month - interval '12 months' then 'current' else 'prior' end as period,
        sum(f.crew_delays)  as crew_delays,
        sum(f.crew_minutes) as crew_minutes,
        sum(f.all_minutes)  as all_minutes
    from {{ ref('fct_station_shift_month') }} as f
    cross join latest as l
    where f.month_start > l.last_month - interval '24 months'
    group by 1, 2
),

pivoted as (
    select
        station_id,
        max(crew_delays)  filter (where period = 'current') as crew_delays,
        max(crew_minutes) filter (where period = 'current') as crew_minutes,
        max(crew_minutes) filter (where period = 'prior')   as crew_minutes_prior,
        max(all_minutes)  filter (where period = 'current') as all_minutes
    from windowed
    group by station_id
)

select
    s.station_id,
    s.station_name,
    s.lines,
    s.weekday_usage,
    p.crew_delays,
    p.crew_minutes,
    p.crew_minutes_prior,
    p.all_minutes,
    rank() over (order by p.crew_minutes desc)                              as minutes_rank,
    rank() over (order by s.weekday_usage desc)                             as usage_rank,
    round(1000.0 * p.crew_minutes / s.weekday_usage, 2)                     as minutes_per_1000_riders,
    round(sum(p.crew_minutes) over (order by p.crew_minutes desc, s.station_id)
        / sum(p.crew_minutes) over (), 4)                                   as cumulative_share
from pivoted as p
inner join {{ ref('dim_station') }} as s using (station_id)
