# January 2024 validation

The [first Compose replay](https://github.com/Hamim-Susmit/nyc-taxi-pipeline/actions/runs/49986057723) ran all four Airflow tasks against the [NYC TLC yellow taxi file](https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-01.parquet). The subsequent workflow compares each field in its output with [the reference JSON](january-2024.json), including the SHA-256 digest. The first build exposed a Docker provider dependency conflict, so subsequent builds also enforce pip check.

| First matching rule | Rows |
|---|---:|
| Missing timestamp or dropoff at or before pickup | 870 |
| Pickup outside January | 18 |
| Missing, nonfinite or nonpositive distance | 59,613 |
| Missing, nonfinite or negative fare or total | 34,144 |
| Accepted | 2,869,979 |
| All source rows | 2,964,624 |

The accepted trips produced 31 daily and 744 hourly groups totaling **$78,478,894.71** in recorded passenger charges. The largest hour across the month was 18:00–18:59 with 206,279 pickups (7.19%). The three busiest hours began at 16:00, 17:00 and 18:00. Compare weekday and weekend patterns before using this observation for staffing. The records describe completed trips and cannot measure unmet demand.

## Pickups by hour of day

```mermaid
xychart-beta
    title "January yellow taxi pickups by local hour"
    x-axis [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23]
    y-axis "Accepted trips" 0 --> 220000
    bar [75241, 50487, 34973, 22947, 15284, 17494, 39415, 80869, 113503, 125618, 135426, 146747, 159908, 165353, 178024, 184000, 184966, 200305, 206279, 178807, 155555, 155911, 138241, 104626]
```

## Data dictionary

| Relation | Grain and fields |
|---|---|
| raw_taxi_trips | One source line. Local pickup and dropoff timestamps, nullable passenger count, trip distance in miles, fare, total and tip in USD. No trip key is inferred. |
| taxi_snapshot | One current source month, file digest and Parquet row count. |
| taxi_quality | Count by first matching rule, including accepted. Passengers and tips may be missing. |
| stg_taxi_trips | Accepted lines using the same seven fields. A January pickup ending in February qualifies. |
| fact_trips_daily | One observed pickup date, trip count and total_revenue. This field sums total_amount, including applicable charges and excluding cash tips. It is not profit. |
| fact_trips_hourly | One observed pickup date and hour (0–23), plus trip count. Missing hours are not filled. |
| taxi_peak_hours | Aggregated trips, monthly percentage and dense rank by pickup hour. |
| taxi_lineage | Source digest last committed by staging and facts. |

See the [TLC field definitions](https://www.nyc.gov/assets/tlc/downloads/pdf/data_dictionary_trip_records_yellow.pdf). Corrections, refunds, zero-distance trips and data errors may all contribute to excluded records. This filtered measure does not represent all TLC collections.

## Five-minute review

1. Open the Actions run and inspect the build, database migrations and four Airflow task logs. Compare the output artifact with the JSON in this directory.
2. In PostgreSQL run the following queries.

```sql
SELECT * FROM taxi_quality ORDER BY rows_count DESC;
SELECT * FROM taxi_peak_hours ORDER BY demand_rank, hour LIMIT 5;
SELECT date, total_trips, total_revenue,
       round(total_revenue / total_trips, 2) AS average_charge
FROM fact_trips_daily ORDER BY total_trips DESC LIMIT 5;
```

3. Confirm the accepted count equals both fact-table sums. Rerun the audit command from the README. Review the month, amount and hash before sharing results.

## Recovery guide

| Symptom | Operator action |
|---|---|
| Download fails | Check TLC publication and outbound HTTPS. Use an available month. HTTP or decoding failures leave the previous raw snapshot intact. |
| Compose initialization fails | Check port 5432, Docker storage, role permissions and the warehouse-init logs. Run schema initialization before Airflow migration. |
| Broken DAG | Check script mounts and run `docker compose run --rm --no-deps airflow-scheduler dags list-import-errors`. |
| No valid trips | Check TAXI_MONTH, input timestamps and the source format. The last committed staging and quality report remain in place. |
| Stale lineage | Stop consuming results. Retry from the first failed task for the same source, then verify all four tasks. Avoid concurrent manual writers. |
| Reference comparison fails | Compare file hashes first. Investigate source revisions separately from code regressions. Review changes before replacing expected results. |
| Web UI missing | Check localhost port 8080 and create a local user. The workflow runs the DAG directly without starting the web UI. |
