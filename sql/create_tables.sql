CREATE TABLE IF NOT EXISTS raw_taxi_trips (
  tpep_pickup_datetime TIMESTAMP,
  tpep_dropoff_datetime TIMESTAMP,
  passenger_count INT,
  trip_distance NUMERIC,
  fare_amount NUMERIC,
  total_amount NUMERIC,
  tip_amount NUMERIC
);

CREATE TABLE IF NOT EXISTS stg_taxi_trips AS
SELECT * FROM raw_taxi_trips WHERE 1=0;

CREATE TABLE IF NOT EXISTS fact_trips_daily (
  date DATE,
  total_trips INT,
  total_revenue NUMERIC
);

CREATE TABLE IF NOT EXISTS fact_trips_hourly (
  date DATE,
  hour INT,
  total_trips INT
);

CREATE TABLE IF NOT EXISTS taxi_snapshot (
    singleton boolean PRIMARY KEY CHECK (singleton),
    month_start date NOT NULL,
    source_sha256 text NOT NULL,
    raw_rows bigint NOT NULL
);

CREATE TABLE IF NOT EXISTS taxi_quality (
    reason text PRIMARY KEY,
    rows_count bigint NOT NULL
);

CREATE OR REPLACE VIEW taxi_peak_hours AS
SELECT hour, SUM(total_trips)::bigint AS trips,
       ROUND(100.0 * SUM(total_trips) / NULLIF(SUM(SUM(total_trips)) OVER (), 0), 2) AS share_pct,
       DENSE_RANK() OVER (ORDER BY SUM(total_trips) DESC) AS demand_rank
FROM fact_trips_hourly GROUP BY hour;

CREATE TABLE IF NOT EXISTS taxi_lineage (
    layer text PRIMARY KEY CHECK (layer IN ('staging', 'facts')),
    source_sha256 text NOT NULL
);
