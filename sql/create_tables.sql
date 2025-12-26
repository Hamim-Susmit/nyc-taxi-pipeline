DROP TABLE IF EXISTS raw_taxi_trips;
DROP TABLE IF EXISTS stg_taxi_trips;
DROP TABLE IF EXISTS fact_trips_daily;
DROP TABLE IF EXISTS fact_trips_hourly;

CREATE TABLE raw_taxi_trips (
  tpep_pickup_datetime TIMESTAMP,
  tpep_dropoff_datetime TIMESTAMP,
  passenger_count INT,
  trip_distance NUMERIC,
  fare_amount NUMERIC,
  total_amount NUMERIC,
  tip_amount NUMERIC
);

CREATE TABLE stg_taxi_trips AS
SELECT * FROM raw_taxi_trips WHERE 1=0;

CREATE TABLE fact_trips_daily (
  date DATE,
  total_trips INT,
  total_revenue NUMERIC
);

CREATE TABLE fact_trips_hourly (
  date DATE,
  hour INT,
  total_trips INT
);
