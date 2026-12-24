-- Attach a physical station, a line and a shift to every incident.
with delays as (
    select * from {{ ref('stg_delays') }}
)

select
    d.*,
    a.location_type,
    a.station,
    case
        when a.location_type = 'line_3' or d.line_text = 'SRT' then 3
        when d.line_text = 'SHP'                   then 4
        when d.line_text = 'BD'                    then 2
        when d.line_text in ('YU', 'YUS')          then 1
        else only_line.line
    end                                             as line,
    s.shift_id
from delays as d
left join {{ source('raw', 'location_aliases') }} as a using (location_text)
-- Where the line is blank or mixed, a station on a single line settles it.
left join (
    select station, min(line) as line
    from {{ source('raw', 'line_stations') }}
    group by station
    having count(*) = 1
) as only_line using (station)
left join {{ source('raw', 'shifts') }} as s
    on  s.day_type = case when extract(isodow from d.service_date) >= 6
                          then 'Weekend' else 'Weekday' end
    and d.service_hour >= s.start_hour
    and d.service_hour <  s.end_hour
