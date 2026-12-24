# Decisions

**Why crew placement and not delay prediction?** Predicting delays leaves open what anyone should do about them. Placing crews is a decision with a limited budget, so a plan can be scored.

**Why PostgreSQL and dbt?** PostgreSQL runs anywhere and Power BI connects to it directly. dbt keeps the SQL in small, tested steps. At 188,000 rows, Spark or a cloud warehouse would add cost and no benefit.

**Why no Airflow?** The source is updated about once a month. One command and a scheduled GitHub Action are enough.

**Why exact optimisation?** A greedy search is simpler, but then a gap between two policies might come from the search. With 70 stations the exact answer takes milliseconds.

**Why bootstrap whole months?** Shifts in the same month share staffing, events and weather. Resampling single shifts would treat them as independent and make the intervals too narrow.

**Why a one-month publication lag?** A plan for June is made in May, when the latest complete month is April. Using May would give the plan data it could not have had.

**Why is weather not in the forecast?** Posts are set weeks ahead, when no useful daily forecast exists.
