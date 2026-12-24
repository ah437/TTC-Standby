{{ config(indexes=[{'columns': ['service_date']}, {'columns': ['station_id']}]) }}
-- Grain: one logged incident on Lines 1, 2 or 4. Line 3 closed in July 2023 and is excluded.
select
    i.incident_id,
    i.service_date,
    i.shift_id::integer                       as shift_id,
    i.service_hour,
    coalesce(st.station_id, 0)                as station_id,
    i.line,
    i.delay_code,
    i.location_type,
    i.delay_minutes,
    i.gap_minutes,
    i.delay_minutes > 0                       as caused_delay,
    i.source_file,
    i.source_row
from {{ ref('int_incidents_located') }} as i
left join {{ ref('dim_station') }} as st on st.station_name = i.station
where i.line is distinct from 3
