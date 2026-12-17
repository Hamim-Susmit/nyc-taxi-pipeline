# NYC Taxi Data Analytics Pipeline

A production-style data engineering pipeline that ingests NYC Taxi trip data, cleans and transforms it, and builds analytics-ready tables using Python, SQL, Airflow, PostgreSQL, and Docker.

## Features
- Raw → Staging → Analytics layered data model
- Automated ingestion and transformations
- Data quality filters and derived fields
- Analytics tables for daily and hourly metrics
- Orchestrated with Airflow
- Fully containerized for reproducible local execution

## Tech Stack
Python · Airflow · PostgreSQL · Docker · SQL · Pandas

## Project Status
MVP version — focused on clarity, structure, and production-style design.

## Local run

Use Docker Compose v2 with a dedicated development volume. Set TAXI_MONTH to a published YYYY-MM partition, then run `docker compose up --build -d`. The initialization services create the warehouse and migrate Airflow metadata. For the first login run `docker compose exec airflow-webserver airflow users create --username analyst --firstname Local --lastname Analyst --role Admin --email analyst@example.invalid` and enter a local password. Open http://localhost:8080, unpause nyc_taxi_pipeline and trigger a run.

Inspect results with `docker compose exec postgres psql -U airflow -d taxi_analytics -c "SELECT * FROM fact_trips_daily ORDER BY date"`. The daily schedule replaces one configured month, so this is a snapshot, not a cumulative warehouse. Failed raw imports roll back. Stage and fact refreshes commit separately. Local credentials are for isolated development only.
