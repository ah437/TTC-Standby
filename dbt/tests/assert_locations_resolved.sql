-- Fail if more than 0.5% of incidents have a location nobody can place.
select avg((location_type = 'unknown')::integer) as unknown_share
from {{ ref('int_incidents_located') }}
having avg((location_type = 'unknown')::integer) > 0.005
