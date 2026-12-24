# R analysis

Three short scripts, each with its own job. They read the clean tables in `powerbi/data`, so you don't need the database.

| Script | Question | Answer |
|---|---|---|
| [`01_explore.R`](01_explore.R) | When and where do crews matter most? | Bloor-Yonge, all day. Delays of 15 minutes or more are 9% of delays but 29% of the lost minutes. |
| [`02_check_weather.R`](02_check_weather.R) | Did I get the snow result right in Python? | Yes. All six estimates match to within 0.001. |
| [`03_long_delays.R`](03_long_delays.R) | Can you tell early which delays will drag on? | Partly. See below. |

Run them from the project folder, for example `Rscript r/01_explore.R`.

![Delays by station and hour](figures/station_hours.png)

![Share of delays and of minutes, by length](figures/delay_lengths.png)

## Predicting long delays

The model is a logistic regression with smooth curves (a GAM). It uses the type of problem, the hour, the line, weekday or weekend, and how busy the station is. It learned from 16,859 delays from 2022 to 2025, and I tested it on 3,552 delays from 2026.

- **Ranking:** AUC is 0.72 (95% interval 0.70 to 0.75), where 0.5 is a coin flip. The riskiest fifth of delays held 40% of the long ones.
- **Exact odds:** not reliable. It expected 12.3% of 2026 delays to run long, and 8.0% did.
- **What drives it:** security problems are the most likely to run long (12% in 2026), and false alarms rarely do (1%).

The type of problem comes from the final log entry. In real life, a dispatcher's first guess could be wrong, so live results would probably be a bit worse.

This was my first version. [The Python version](../docs/mlops.md) fixes most of that problem and is the one the API uses.
