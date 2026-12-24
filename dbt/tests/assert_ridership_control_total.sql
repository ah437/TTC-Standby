-- Station usage counts people getting on and off, so it is twice the line boardings
-- the TTC publishes: 625,467 (Line 1), 403,582 (Line 2), 38,705 (Line 4).
with published(line, boardings) as (values (1, 625467), (2, 403582), (4, 38705))
select p.line, p.boardings, sum(s.weekday_usage) as station_usage
from published as p
inner join {{ source('raw', 'line_stations') }} as s on s.line = p.line
group by p.line, p.boardings
having abs(sum(s.weekday_usage) - 2 * p.boardings) > 2
