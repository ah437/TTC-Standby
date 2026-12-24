-- 70 stations x 8 shifts for every month, with no gaps.
select month_start, count(*) as rows_found
from {{ ref('fct_station_shift_month') }}
group by month_start
having count(*) <> 70 * 8
