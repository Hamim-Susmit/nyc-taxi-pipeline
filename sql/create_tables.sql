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
