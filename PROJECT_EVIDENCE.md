# Current evidence

[January 2024 replay and limitations](docs/validation.md). The full DAG ran in Docker Compose against the published Parquet file. Earlier snapshots below describe their own commits.

# Project evidence

Ingestion reads January 2024 NYC yellow taxi Parquet data and inserts seven fields into PostgreSQL. Airflow DAG, staging and analytics scripts exist; full execution and row counts unverified.

AI-assisted restoration; original authorship and runtime results not verified. Test execution is recorded below.


## Historical functional CI snapshot

Tested commit: `d13503342e70bd97ad22847c4adb3c97a5527e4a`.

- [functional](https://github.com/Hamim-Susmit/nyc-taxi-pipeline/actions/runs/49958118436/job/153986322773): in_progress
- [functional](https://github.com/Hamim-Susmit/nyc-taxi-pipeline/actions/runs/49958111025/job/153986299045): success

Synthetic fixtures only; no production results or full dataset validation claimed.


## Completed functional validation

Both functional checks succeeded for commit d13503342e70bd97ad22847c4adb3c97a5527e4a. [CI job](https://github.com/Hamim-Susmit/nyc-taxi-pipeline/actions/runs/49958118436/job/153986322773). Synthetic staging and analytics ran twice; two valid trips, revenue 37, hourly count 2; zero-distance trip excluded.

These are synthetic test assertions, not business outcomes.

## Restoration CI after trigger consolidation

GitHub Actions passed on `7365b19e7b390a0a97cd8f367f7a761767d01f29` with one job per workflow.

- [functional](https://github.com/Hamim-Susmit/nyc-taxi-pipeline/actions/runs/49959556068/job/153991161298) passed
- [test](https://github.com/Hamim-Susmit/nyc-taxi-pipeline/actions/runs/49959556043/job/153991160487) passed

These checks cover the selected tests and fixtures only. Full production runs remain unverified.
