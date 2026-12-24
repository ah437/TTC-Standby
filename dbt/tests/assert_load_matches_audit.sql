-- Rows in the table must equal the rows recorded by the latest successful load of each file.
with latest as (
    select distinct on (source_file) source_file, rows_loaded, rows_rejected
    from {{ source('raw', 'load_audit') }}
    where status = 'loaded'
    order by source_file, load_id desc
),

stored as (
    select source_file, count(*) as rows_stored
    from {{ source('raw', 'subway_delays') }}
    group by source_file
)

select *
from latest
full join stored using (source_file)
where rows_loaded is distinct from rows_stored
