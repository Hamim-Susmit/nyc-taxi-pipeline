from contextlib import closing
import os
import psycopg2


def run_transform():
    with closing(psycopg2.connect(
        host=os.environ["POSTGRES_HOST"], dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"], password=os.environ["POSTGRES_PASSWORD"]
    )) as conn, conn, conn.cursor() as cur:
        month = os.getenv("TAXI_MONTH", "2024-01") + "-01"
        cur.execute("LOCK TABLE raw_taxi_trips IN SHARE MODE")
        cur.execute("SELECT month_start = %s FROM taxi_snapshot", (month,))
        if cur.fetchone() != (True,):
            raise ValueError("Source month differs from configured month")
        cur.execute("""
            CREATE TEMP TABLE classified ON COMMIT DROP AS
            SELECT r.*, CASE
                WHEN tpep_pickup_datetime IS NULL OR tpep_dropoff_datetime IS NULL
                     OR tpep_dropoff_datetime <= tpep_pickup_datetime THEN 'invalid_time'
                WHEN tpep_pickup_datetime < %s::date
                     OR tpep_pickup_datetime >= %s::date + INTERVAL '1 month' THEN 'outside_month'
                WHEN trip_distance IS NULL OR trip_distance <= 0
                     OR trip_distance >= 'Infinity'::numeric THEN 'invalid_distance'
                WHEN fare_amount IS NULL OR fare_amount < 0 OR fare_amount >= 'Infinity'::numeric
                     OR total_amount IS NULL OR total_amount < 0
                     OR total_amount >= 'Infinity'::numeric THEN 'invalid_amount'
                ELSE 'accepted' END AS reason
            FROM raw_taxi_trips r
        """, (month, month))
        cur.execute("TRUNCATE stg_taxi_trips, taxi_quality")
        cur.execute("INSERT INTO taxi_quality SELECT reason, count(*) FROM classified GROUP BY reason")
        cur.execute("""
            INSERT INTO stg_taxi_trips
            SELECT tpep_pickup_datetime, tpep_dropoff_datetime, passenger_count,
                   trip_distance, fare_amount, total_amount, tip_amount
            FROM classified WHERE reason = 'accepted'
        """)
        if not cur.rowcount:
            raise ValueError("No valid trips. Prior staging retained.")
        cur.execute("""
            INSERT INTO taxi_lineage SELECT 'staging', source_sha256 FROM taxi_snapshot
            ON CONFLICT (layer) DO UPDATE SET source_sha256 = excluded.source_sha256
        """)
