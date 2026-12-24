-- The monthly grid must carry exactly the minutes in the incident table.
select 1 as problem
where (select sum(all_minutes) from {{ ref('fct_station_shift_month') }})
   <> (select sum(delay_minutes) from {{ ref('fct_incident') }}
       where station_id > 0 and service_date >= date '2018-01-01')
