# Project evidence

Ingestion reads January 2024 NYC yellow taxi Parquet data and inserts seven fields into PostgreSQL. Airflow DAG, staging and analytics scripts exist; full execution and row counts unverified.

AI-assisted restoration; original authorship and runtime results not verified. Tests added but not executed.


## Functional CI snapshot

Tested commit: `d13503342e70bd97ad22847c4adb3c97a5527e4a`.

- [functional](https://github.com/Hamim-Susmit/nyc-taxi-pipeline/actions/runs/49958118436/job/153986322773): in_progress
- [functional](https://github.com/Hamim-Susmit/nyc-taxi-pipeline/actions/runs/49958111025/job/153986299045): success

Synthetic fixtures only; no production results or full dataset validation claimed.


## Completed functional validation

Both functional checks succeeded for commit d13503342e70bd97ad22847c4adb3c97a5527e4a. [CI job](https://github.com/Hamim-Susmit/nyc-taxi-pipeline/actions/runs/49958118436/job/153986322773). Synthetic staging and analytics ran twice; two valid trips, revenue 37, hourly count 2; zero-distance trip excluded.

These are synthetic test assertions, not business outcomes.
