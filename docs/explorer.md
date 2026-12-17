# Yellow taxi demand explorer

Use this dashboard to compare demand across days, explore the busiest local pickup hours and export daily aggregates. The dashboard reads the snapshot each time you load the page. Buttons and charts operate on that single response, so the cards, chart and CSV use the same selection.

![January 2024 demand explorer](demand.png)

## Run locally

Complete the [Airflow replay](../README.md#reproduce-the-run) first. If you already have a local warehouse from a previous checkout, rerun the warehouse initializer to install the reporting layer. It uses the existing PostgreSQL service.

```bash
docker compose run --rm warehouse-init
docker compose up -d --no-deps dashboard
curl -f http://127.0.0.1:8090/days
```

Open [the local explorer](http://127.0.0.1:8090/). Choose **Weekdays** and **Weekends**. Compare trips per observed day because the groups cover different numbers of dates. Switch the daily metric to passenger charges, focus a bar for its value and select **Export CSV**. The download contains the selected dates, accepted trips and USD charges. The weekday-by-hour grid averages each cell over dates with a reported observation for that hour. Blank cells indicate missing observations. Color scales adjust to the selection.

## Virtual reporting database

```mermaid
flowchart LR
    A[Daily and hourly facts] --> B[Published days view]
    C[Lineage and quality] --> B
    B -->|postgres_fdw| D[Foreign table in taxi_reporting]
    D --> E[Read-only Python endpoint]
    E --> F[Browser and CSV]
```

The Compose cluster hosts two separate databases for warehouse and reporting. No second trip dataset is stored. The foreign table queries the warehouse view at request time. The reporting role maps to a source reader with SELECT on the aggregate view. The server disables foreign writes. These fixed credentials are for local testing only. Keep the services bound to loopback.

Inspect the foreign table directly after initialization.

```bash
docker compose exec postgres psql -U taxi_dashboard -d taxi_reporting -c "SELECT service_date, total_trips, total_revenue FROM taxi_days ORDER BY total_trips DESC LIMIT 5"
```

The endpoint exposes one date per row, passenger charges rounded to integer cents and a JSON object of local pickup hour counts. Average charge divides selected charges by selected trips. Peak hour ranks summed pickups, resolving ties to the earliest hour. The dashboard does not estimate unmet demand or driver income.

## Troubleshooting

- **No verified rows** — inspect the Airflow audit, raw digest, both lineage records and daily/hourly reconciliation. Reload after the pipeline finishes. Previously loaded pages retain their snapshot until reload.
- **HTTP 503** — check `docker compose logs dashboard`, the warehouse initializer, the foreign server mapping and database connectivity. A missing reporting schema requires the initializer.
- **Connection refused** — confirm the dashboard service is running and port 8090 is free. Build the Airflow image first because both services use it.
- **Unexpected totals** — reset to All days and compare with the [January audit](january-2024.json). The report includes accepted rows only.
