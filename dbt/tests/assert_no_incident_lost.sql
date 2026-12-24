-- Every raw row must be a fact, a removed duplicate, or a Line 3 incident.
with counts as (
    select
        (select count(*) from {{ source('raw', 'subway_delays') }})   as raw_rows,
        (select count(*) from {{ ref('stg_delays') }})                as unique_rows,
        (select count(*) from {{ ref('int_incidents_located') }})     as located_rows,
        (select count(*) from {{ ref('int_incidents_located') }} where line = 3) as line_3_rows,
        (select count(*) from {{ ref('fct_incident') }})              as fact_rows
)
select * from counts
where located_rows <> unique_rows
   or fact_rows + line_3_rows <> unique_rows
   or raw_rows - unique_rows > raw_rows * 0.005
