-- Seventy physical stations, plus an "unassigned" member for line-wide and yard incidents.
-- The four interchanges are one place each, because a crew there serves both lines.
select
    row_number() over (order by min(line), min(sequence))::integer as station_id,
    station                                                        as station_name,
    min(line)::integer                                             as primary_line,
    string_agg(line::text, ' and ' order by line)                  as lines,
    count(*) > 1                                                   as is_interchange,
    sum(weekday_usage)::integer                                    as weekday_usage,
    avg(latitude)                                                  as latitude,
    avg(longitude)                                                 as longitude
from {{ source('raw', 'line_stations') }}
group by station

union all

select 0, 'Not at a station', null, null, false, null, null, null
