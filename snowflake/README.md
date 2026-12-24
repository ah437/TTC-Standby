# Snowflake

PostgreSQL is where I clean and test the data. Snowflake is where the finished tables go, so a Power BI report or another analyst can use them without running anything on my laptop.

| File | What it does |
|---|---|
| [`01_account.sql`](01_account.sql) | Creates a small warehouse that shuts off after a minute, with a monthly spending limit |
| [`02_objects.sql`](02_objects.sql) | Creates the stage and tables |
| [`03_merge.sql`](03_merge.sql) | Adds new incidents, fixes corrected ones and removes withdrawn ones |
| [`04_views.sql`](04_views.sql) | Easy-to-read views for reports |
| [`05_questions.sql`](05_questions.sql) | Three questions, answered in SQL |

[`standby/publish.py`](../standby/publish.py) runs files 02 to 05 in order. After loading, it compares the row count, total minutes, stations and dates with PostgreSQL, and stops if anything is different.

## Try it without an account

```bash
python -m standby publish-local
```

This uses [fakesnow](https://github.com/tekumara/fakesnow), which runs Snowflake SQL on your computer. **It's how I tested everything here. I haven't run it on a live Snowflake account yet.** File 01 can't be tested this way, because fakesnow has no warehouses.

## Use a real account

1. Run `01_account.sql` in a Snowflake worksheet.
2. Copy `.env.example` to `.env` and fill it in. If your account needs a second login step, use a programmatic access token as the password.
3. Run `python -m standby publish`.

## What the questions showed

**Which stations are getting worse?** Spadina, St George and Kennedy had the biggest increases over the last 12 months. ([results](results/stations_getting_worse.csv))

**Is it just a few terrible days?** No. The worst tenth of days had about 20% of the lost minutes. Trouble is spread across the year, which supports having crews on regular shifts. ([results](results/worst_days_share.csv))

**Does trouble come back?** Sometimes. At Bloor-Yonge, 14.5% of delays came within about two hours of an earlier one, the most of any station with at least 50 delays. ([results](results/repeat_trouble.csv))
