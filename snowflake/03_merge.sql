-- Bring the landing tables into ANALYTICS.
-- The City sometimes corrects old entries, so a plain append would leave wrong rows behind.
-- MERGE adds new incidents and updates only the ones that changed.
merge into analytics.fct_incident as target
using landing.fct_incident as source
    on target.incident_id = source.incident_id
when matched and (
       target.service_date <> source.service_date
    or target.shift_id <> source.shift_id
    or target.service_hour <> source.service_hour
    or target.station_id <> source.station_id
    or target.line is distinct from source.line
    or target.delay_code <> source.delay_code
    or target.delay_minutes <> source.delay_minutes
    or target.gap_minutes <> source.gap_minutes
) then update set
    service_date = source.service_date, shift_id = source.shift_id,
    service_hour = source.service_hour, station_id = source.station_id, line = source.line,
    delay_code = source.delay_code, delay_minutes = source.delay_minutes,
    gap_minutes = source.gap_minutes, updated_at = current_timestamp()
when not matched then insert (
    incident_id, service_date, shift_id, service_hour, station_id, line,
    delay_code, delay_minutes, gap_minutes, updated_at)
values (
    source.incident_id, source.service_date, source.shift_id, source.service_hour,
    source.station_id, source.line, source.delay_code, source.delay_minutes,
    source.gap_minutes, current_timestamp());

-- Remove incidents that are no longer in the published data.
delete from analytics.fct_incident
where incident_id not in (select incident_id from landing.fct_incident);

-- The lookup tables are tiny, so replacing them is simpler than merging.
insert overwrite into analytics.dim_station select * from landing.dim_station;
insert overwrite into analytics.dim_shift select * from landing.dim_shift;
insert overwrite into analytics.dim_delay_code select * from landing.dim_delay_code;
