-- What Power BI and analysts see. Names and rules live here once, not in every report.
create or replace view analytics.incidents as
select
    f.incident_id,
    f.service_date,
    date_trunc('month', f.service_date)::date as month_start,
    f.service_hour,
    sh.shift_name,
    st.station_id,
    st.station_name,
    st.weekday_usage,
    f.line,
    c.category,
    c.description as cause,
    c.is_crew_addressable,
    f.delay_minutes
from analytics.fct_incident as f
inner join analytics.dim_shift as sh on sh.shift_id = f.shift_id
inner join analytics.dim_station as st on st.station_id = f.station_id
inner join analytics.dim_delay_code as c on c.delay_code = f.delay_code;

create or replace view analytics.monthly_kpis as
select
    month_start,
    count(*)                                             as incidents,
    count_if(delay_minutes > 0)                          as delays,
    sum(delay_minutes)                                   as delay_minutes,
    sum(iff(is_crew_addressable, delay_minutes, 0))      as crew_minutes,
    div0(sum(iff(is_crew_addressable, delay_minutes, 0)), sum(delay_minutes)) as crew_share
from analytics.incidents
where service_date >= '2018-01-01'
group by month_start;
