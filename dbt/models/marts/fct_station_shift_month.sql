{{ config(indexes=[{'columns': ['month_start', 'shift_id', 'station_id'], 'unique': True}]) }}
-- Grain: station x shift x month, zeros included. The planner and the forecast both read this.
-- Zeros matter: a quiet station is information, and it is lost if only incidents are kept.
with months as (
    select distinct month_start from {{ ref('dim_date') }}
    where month_start >= date '2018-01-01'
),

shift_days as (
    select d.month_start, s.shift_id, count(*)::integer as days_in_month
    from {{ ref('dim_date') }} as d
    inner join {{ ref('dim_shift') }} as s
        on (s.day_type = 'Weekend') = d.is_weekend
    group by 1, 2
),

totals as (
    select
        date_trunc('month', f.service_date)::date                      as month_start,
        f.shift_id,
        f.station_id,
        count(*)                                                       as incidents,
        count(*) filter (where c.is_crew_addressable)                  as crew_incidents,
        count(*) filter (where c.is_crew_addressable and f.caused_delay) as crew_delays,
        coalesce(sum(f.delay_minutes) filter (where c.is_crew_addressable), 0) as crew_minutes,
        sum(f.delay_minutes)                                           as all_minutes
    from {{ ref('fct_incident') }} as f
    inner join {{ ref('dim_delay_code') }} as c using (delay_code)
    where f.station_id > 0
    group by 1, 2, 3
)

select
    m.month_start,
    s.shift_id,
    st.station_id,
    sd.days_in_month,
    coalesce(t.incidents, 0)::integer      as incidents,
    coalesce(t.crew_incidents, 0)::integer as crew_incidents,
    coalesce(t.crew_delays, 0)::integer    as crew_delays,
    coalesce(t.crew_minutes, 0)::integer   as crew_minutes,
    coalesce(t.all_minutes, 0)::integer    as all_minutes
from months as m
cross join {{ ref('dim_shift') }} as s
cross join (select station_id from {{ ref('dim_station') }} where station_id > 0) as st
inner join shift_days as sd
    on sd.month_start = m.month_start and sd.shift_id = s.shift_id
left join totals as t
    on t.month_start = m.month_start and t.shift_id = s.shift_id and t.station_id = st.station_id
