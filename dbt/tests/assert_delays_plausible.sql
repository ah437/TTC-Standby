-- A delay cannot be negative or longer than a day.
select * from {{ ref('fct_incident') }}
where delay_minutes < 0 or delay_minutes >= 1440
