select
    shift_id::integer as shift_id, shift_name, day_type, daypart,
    start_hour::integer as start_hour, end_hour::integer as end_hour,
    hours_per_day::integer as hours_per_day
from {{ source('raw', 'shifts') }}
