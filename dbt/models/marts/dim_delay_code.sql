select
    code             as delay_code,
    description,
    category,
    crew_addressable as is_crew_addressable,
    published        as is_in_published_list
from {{ source('raw', 'delay_codes') }}
