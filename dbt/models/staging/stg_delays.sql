-- One typed row per logged incident, with exact duplicate log entries removed.
with typed as (
    select
        source_file,
        source_row::integer                                        as source_row,
        incident_date::timestamp::date                             as incident_date,
        left(trim(incident_time), 5)::time                         as incident_time,
        trim(location_text)                                        as location_text,
        upper(trim(delay_code))                                    as delay_code,
        min_delay::integer                                         as delay_minutes,
        min_gap::integer                                           as gap_minutes,
        nullif(upper(trim(bound)), '')                             as bound,
        nullif(upper(trim(line_text)), '')                         as line_text,
        nullif(vehicle::integer, 0)                                as vehicle
    from {{ source('raw', 'subway_delays') }}
),

numbered as (
    select
        *,
        row_number() over (
            partition by incident_date, incident_time, location_text, delay_code,
                         delay_minutes, gap_minutes, bound, line_text, vehicle
            order by source_file, source_row
        ) as copy_number
    from typed
)

select
    md5(source_file || ':' || source_row)                          as incident_id,
    incident_date,
    incident_time,
    -- The subway day runs past midnight: a 1 a.m. incident belongs to the night before.
    case when incident_time < time '05:00'
         then incident_date - 1 else incident_date end             as service_date,
    case when incident_time < time '05:00'
         then extract(hour from incident_time)::integer + 24
         else extract(hour from incident_time)::integer end        as service_hour,
    location_text,
    delay_code,
    delay_minutes,
    gap_minutes,
    bound,
    line_text,
    vehicle,
    source_file,
    source_row
from numbered
where copy_number = 1
