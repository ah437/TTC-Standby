-- Network KPIs by month, with rolling and year-over-year comparisons.
with monthly as (
    select
        date_trunc('month', f.service_date)::date                        as month_start,
        count(*)                                                         as incidents,
        count(*) filter (where f.caused_delay)                           as delays,
        sum(f.delay_minutes)                                             as delay_minutes,
        coalesce(sum(f.delay_minutes) filter (where c.is_crew_addressable), 0) as crew_minutes,
        count(*) filter (where f.delay_minutes >= 15)                    as major_delays,
        percentile_cont(0.5) within group (order by f.delay_minutes)
            filter (where f.caused_delay)                                as median_delay
    from {{ ref('fct_incident') }} as f
    inner join {{ ref('dim_delay_code') }} as c using (delay_code)
    where f.service_date >= date '2018-01-01'
    group by 1
)

select
    *,
    round(crew_minutes::numeric / nullif(delay_minutes, 0), 4)           as crew_share,
    round(avg(delay_minutes) over (
        order by month_start rows between 11 preceding and current row), 1) as delay_minutes_12m_avg,
    lag(delay_minutes, 12) over (order by month_start)                   as delay_minutes_year_ago,
    round(delay_minutes::numeric
        / nullif(lag(delay_minutes, 12) over (order by month_start), 0) - 1, 4) as yoy_change
from monthly
