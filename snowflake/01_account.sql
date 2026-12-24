-- Run once by hand in a Snowflake worksheet, as ACCOUNTADMIN.
-- The smallest warehouse is plenty for this data, and it switches off after a minute.
create warehouse if not exists standby_wh
    warehouse_size = 'XSMALL'
    auto_suspend = 60
    auto_resume = true
    initially_suspended = true;

-- Stops the warehouse if the project ever uses more than 5 credits in a month.
create resource monitor if not exists standby_limit with
    credit_quota = 5
    frequency = monthly
    start_timestamp = immediately
    triggers on 80 percent do notify
             on 100 percent do suspend;

alter warehouse standby_wh set resource_monitor = standby_limit;
