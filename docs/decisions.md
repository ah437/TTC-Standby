# Decisions

**Why crew placement and not delay prediction?** Predicting delays leaves open what anyone should do about them. Placing crews is a decision with a limited budget, so a plan can be scored.

**Why PostgreSQL and dbt?** PostgreSQL runs anywhere and Power BI connects to it directly. dbt keeps the SQL in small, tested steps. At 188,000 rows, a big-data tool like Spark would add work and no benefit.

**Why no Airflow?** The source is updated about once a month. One command and a scheduled GitHub Action are enough.

**Why exact optimisation?** A greedy search is simpler, but then a gap between two policies might come from the search. With 70 stations the exact answer takes milliseconds.

**Why bootstrap whole months?** Shifts in the same month share staffing, events and weather. Resampling single shifts would treat them as independent and make the intervals too narrow.

**Why a one-month publication lag?** A plan for June is made in May, when the latest complete month is April. Using May would give the plan data it could not have had.

**Why is weather not in the forecast?** Posts are set weeks ahead, when no useful daily forecast exists.

**What if the City renames a column?** Known variants are accepted, and the list is in `standby/contract.py`. An unknown name stops the load with a message that says which column is missing. The previous data stays in place.

**Why reload a whole file and not just new rows?** The City reissues the current file each month and can correct old entries. Rows have no stable ID, so replacing the file's rows is the only way to pick up corrections without duplicates.

**Why both PostgreSQL and Snowflake?** They do different jobs. PostgreSQL is free, runs anywhere and lets every change be tested before anyone sees it. Snowflake is a shared place for the finished tables, so reports do not depend on one laptop. The data is small enough that PostgreSQL alone would work. The cost is one more thing to maintain, and the reconciliation check is there to catch the two drifting apart.

**Why R as well as Python?** Python runs the pipeline. R is used where it is strong: quick exploration, statistical models and charts. Fitting the weather model in both also gives an independent check on the code.

**Why add delay prediction after all?** Crew placement is still the main decision. The delay model helps with the next one: when two delays start at once, which needs a crew first?

**Why Docker and Kubernetes for one small model?** Docker means the API runs the same way on any computer. Kubernetes is more than one model needs, so it is a single short file: two copies, a health check and a memory limit. CI deploys it on a temporary cluster to prove that it works.

**Why not DVC?** It versions data that is too big for Git. The raw files here are about 11 MB and already in the repository, with checksums, so Git does the job.

**Why not Evidently for drift?** The model has six inputs. The two checks it needs are about 30 lines in `standby/ml/lifecycle.py`, and writing them meant I had to understand them.

**Why not SageMaker or Azure ML?** They would cost money to keep running and hide the steps I wanted to learn. The Docker image could be deployed to either one.
