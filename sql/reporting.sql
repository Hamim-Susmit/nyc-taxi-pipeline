-- Local demo only. Execute as the Compose initializer in taxi_analytics.
SELECT 'CREATE ROLE taxi_reader LOGIN PASSWORD ''local_reader'''
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname='taxi_reader') \gexec
SELECT 'CREATE ROLE taxi_dashboard LOGIN PASSWORD ''local_dashboard'''
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname='taxi_dashboard') \gexec

CREATE OR REPLACE VIEW public.published_days AS
WITH hours AS (
    SELECT date, jsonb_object_agg(hour::text, total_trips) AS pickups,
           sum(total_trips) AS trips
    FROM fact_trips_hourly GROUP BY date
)
SELECT d.date AS service_date, d.total_trips, d.total_revenue, h.pickups
FROM fact_trips_daily d JOIN hours h USING (date)
CROSS JOIN taxi_snapshot s
WHERE (SELECT count(*) FROM taxi_lineage WHERE source_sha256=s.source_sha256)=2
  AND NOT EXISTS (
    SELECT FROM fact_trips_daily f FULL JOIN hours t USING (date)
    WHERE f.total_trips IS DISTINCT FROM t.trips
  )
  AND (SELECT sum(total_trips) FROM fact_trips_daily) =
      (SELECT rows_count FROM taxi_quality WHERE reason='accepted');

CREATE OR REPLACE VIEW public.published_mix AS
SELECT d.*, m.bands
FROM published_days d JOIN (
    SELECT service_date, jsonb_agg(jsonb_build_object(
        'band', band, 'trips', trips, 'cents', round(charges * 100),
        'timed', timed_trips, 'seconds', timed_seconds
    ) ORDER BY band) AS bands
    FROM fact_trip_mix GROUP BY service_date
) m USING (service_date);

GRANT SELECT ON public.published_days, public.published_mix TO taxi_reader;
SELECT 'CREATE DATABASE taxi_reporting' WHERE NOT EXISTS
    (SELECT FROM pg_database WHERE datname='taxi_reporting') \gexec
\connect taxi_reporting
CREATE EXTENSION IF NOT EXISTS postgres_fdw;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
CREATE SERVER IF NOT EXISTS taxi_source FOREIGN DATA WRAPPER postgres_fdw
    OPTIONS (host 'postgres', dbname 'taxi_analytics', port '5432', updatable 'false');
ALTER SERVER taxi_source OPTIONS (SET host 'postgres');
CREATE USER MAPPING IF NOT EXISTS FOR taxi_dashboard SERVER taxi_source
    OPTIONS (user 'taxi_reader', password 'local_reader');
GRANT USAGE ON FOREIGN SERVER taxi_source TO taxi_dashboard;
CREATE FOREIGN TABLE IF NOT EXISTS public.taxi_days (
    service_date date, total_trips integer, total_revenue numeric, pickups jsonb
) SERVER taxi_source OPTIONS (schema_name 'public', table_name 'published_days');
GRANT SELECT ON public.taxi_days TO taxi_dashboard;

CREATE FOREIGN TABLE IF NOT EXISTS public.taxi_mix (
    service_date date, total_trips integer, total_revenue numeric, pickups jsonb, bands jsonb
) SERVER taxi_source OPTIONS (schema_name 'public', table_name 'published_mix');
GRANT SELECT ON public.taxi_mix TO taxi_dashboard;
