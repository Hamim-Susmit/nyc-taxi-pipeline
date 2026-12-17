# NYC Taxi Intelligence Platform

Explore 39.7 million accepted yellow taxi trips across all 12 months of 2024. Compare 263 zones, review holiday and weather patterns, and evaluate next-day demand forecasts against a prior-week baseline.

[Open the public dashboard](https://nyc-taxi-intelligence-2024.ishan-ahmed.chatgpt.site) · [Annual build and field guide](annual/README.md) · [Power BI project](docs/PowerBI.zip) · [Forecast view](docs/forecast.png) · [January dashboard](docs/explorer.md)

![2024 taxi zone map and ranked demand](docs/zones.png)

## Forecast evaluation

On the 31 December holdout dates, Extra Trees reduced mean absolute error by 48.6% relative to repeating the same weekday one week earlier. The model used prior observed demand, calendar features and a fixed November training cutoff. The [technical guide](annual/README.md) explains what this test can establish.

![December holdout, daily counts and unusual days](docs/forecast.png)

## January engineering replay

Replay a published NYC Taxi and Limousine Commission month with Airflow, PostgreSQL and Docker Compose. The loader streams Parquet into a temporary file and copies seven columns in 50,000-row batches. A final audit compares each daily and hourly group against staged trips and checks the source identity.

**January 2024** · 2,964,624 input trips · 2,869,979 accepted · 744 hourly groups · $78,478,894.71 recorded charges.

[Results, chart, dictionary and troubleshooting](docs/validation.md) · [Reference metrics](docs/january-2024.json) · [CI workflow](.github/workflows/tlc-replay.yml) · [TLC source](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page)

## Interactive analytics and data virtualization

[Open the dashboard guide](docs/explorer.md) · [View the reporting SQL](sql/reporting.sql) · [Browser verification](https://github.com/Hamim-Susmit/nyc-taxi-pipeline/actions/runs/49988529101)

![January 2024 yellow taxi demand dashboard](docs/demand.png)

The busiest pickup hour shifted two hours earlier on weekends. Daily volume differed by only about 1.2%. For service planning, compare the timing of trips across more months before changing shift coverage.

| January selection | Trips per day | Average charge | Peak hour |
|---|---:|---:|---|
| 23 weekdays | 92,869 | $27.77 | 6 PM |
| 8 weekend days | 91,748 | $26.12 | 4 PM |

After replay, run `docker compose up -d --no-deps dashboard` and open [localhost:8090](http://127.0.0.1:8090/). A separate reporting database reads the published warehouse aggregates through PostgreSQL foreign tables. Switch metrics, compare weekdays with weekends and export your selection without copying raw records.

## Trip mix and hourly patterns

[Offline dashboard](docs/taxi-explorer.html) · [Parquet export](docs/trip_mix.parquet) · [Feature definitions and DuckDB queries](docs/explorer.md#trip-mix-and-hourly-comparison)

Download the HTML file from GitHub and open it locally. Its January data is embedded. The live dashboard reads from PostgreSQL when the page loads.

![Trip and charge shares by distance, plus weekday and weekend pickup curves](docs/patterns.png)

- **Trip length** — 226,294 trips of at least 10 miles accounted for 7.9% of pickups and 24.7% of passenger charges. They averaged $85.59 per trip. The most frequent band, 1 to under 3 miles, averaged $20.25.
- **Timing** — midnight to 1 AM averaged 4,705 pickups per weekend date versus 1,635 on weekdays. At 8 AM the pattern reversed, with 1,778 versus 4,316. Dates follow the pickup timestamp, so early Saturday includes trips after Friday night.
- **Duration** — weekday trips averaged 15.39 minutes versus 13.69 on weekends after excluding 1,944 durations over three hours. Differences in routes and trip length could explain part of the gap.

These are January observations. Charges do not measure profit, and pickup counts cannot tell us how many people failed to find a taxi.

## Architecture

```mermaid
flowchart LR
    A[TLC Parquet] --> B[Stream and hash]
    B --> C[(Raw snapshot)]
    C --> D[Classify rows]
    D --> E[(Staging)]
    D --> F[Quality counts]
    E --> G[Daily and hourly facts]
    G --> H[Peak hours]
    G --> I[Snapshot audit]
    F --> I
```

## Reproduce the run

Use Linux with Docker Compose v2, outbound HTTPS, free disk for the Airflow image, PostgreSQL and temporary tables, and an isolated development volume. From the repository root run the following commands. On Linux the bind-mounted log directory must be writable by container UID 50000.

```bash
export TAXI_MONTH=2024-01
mkdir -p airflow/logs
sudo chown 50000:0 airflow/logs
docker compose build airflow-init
docker compose up -d postgres
docker compose run --rm warehouse-init
docker compose run --rm --no-deps airflow-init
docker compose run --rm --no-deps airflow-scheduler dags test nyc_taxi_pipeline 2024-02-01
docker compose run --rm --no-deps --entrypoint python airflow-scheduler /opt/airflow/scripts/audit_snapshot.py
docker compose exec postgres psql -U airflow -d taxi_analytics -c "SELECT * FROM taxi_peak_hours ORDER BY demand_rank, hour"
```

The logical date passed to Airflow does not select the input. Set TAXI_MONTH before starting containers. The DAG refreshes one snapshot daily. Changing the month replaces the previous snapshot. Each layer commits separately. Only use a snapshot after verify_snapshot succeeds. The file digest detects a different source even when counts match. For repeated loads of identical bytes the digest identifies the file, not a unique execution.

## Optional scheduler and UI

After initialization, run `docker compose up -d --no-deps airflow-scheduler airflow-webserver`. For the first login use `docker compose exec airflow-webserver airflow users create --username analyst --firstname Local --lastname Analyst --role Admin --email analyst@example.invalid` and enter a local password. Open http://localhost:8080, inspect nyc_taxi_pipeline and unpause it for scheduled execution. Avoid running the manual replay alongside the scheduler. Use `docker compose stop` to stop services and retain data.

The Compose credentials are for a private local demo. CI validates a containerized DAG execution, not continuous scheduling, public deployment or production security.

## Tests

Run `python -m pip install -r requirements.txt pytest` on Python 3.11 followed by `python -m pytest -q tests/test_ingest.py` for the offline HTTP failure check. Database fixtures replace raw and derived data. Use only a disposable database with TEST_DB_URL and the four POSTGRES variables targeting the same instance, as in [functional CI](.github/workflows/functional-tests.yml). Run `python -m pytest -q tests/test_functional_restoration.py tests/test_snapshot.py` there. The real replay uses a separate Compose database.
