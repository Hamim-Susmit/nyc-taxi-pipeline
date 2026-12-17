from contextlib import closing
import os
import psycopg2


def run_analytics():
    with closing(psycopg2.connect(
        host=os.environ["POSTGRES_HOST"], dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"], password=os.environ["POSTGRES_PASSWORD"]
    )) as conn, conn, conn.cursor() as cur:
        cur.execute("LOCK TABLE raw_taxi_trips IN SHARE MODE")
        cur.execute("LOCK TABLE stg_taxi_trips IN SHARE MODE")
        cur.execute("""
            SELECT EXISTS (SELECT FROM taxi_snapshot s WHERE NOT EXISTS (
                SELECT FROM taxi_lineage l WHERE l.layer = 'staging'
                    AND l.source_sha256 = s.source_sha256))
        """)
        if cur.fetchone()[0]:
            raise ValueError("Stale staging snapshot")
        cur.execute("TRUNCATE fact_trips_daily")
        cur.execute("""
            INSERT INTO fact_trips_daily
            SELECT
                DATE(tpep_pickup_datetime) AS date,
                COUNT(*) AS total_trips,
                SUM(total_amount) AS total_revenue
            FROM stg_taxi_trips
            GROUP BY 1
        """)

        cur.execute("TRUNCATE fact_trips_hourly")
        cur.execute("""
            INSERT INTO fact_trips_hourly
            SELECT
                DATE(tpep_pickup_datetime),
                EXTRACT(HOUR FROM tpep_pickup_datetime),
                COUNT(*)
            FROM stg_taxi_trips
            GROUP BY 1,2
        """)
        cur.execute("""
            SELECT COUNT(*) > 0 AND COUNT(*) = (SELECT SUM(total_trips) FROM fact_trips_daily)
                AND COUNT(*) = (SELECT SUM(total_trips) FROM fact_trips_hourly)
                AND SUM(total_amount) = (SELECT SUM(total_revenue) FROM fact_trips_daily)
                AND COUNT(*) = (SELECT rows_count FROM taxi_quality WHERE reason = 'accepted')
            FROM stg_taxi_trips
        """)
        if cur.fetchone() != (True,):
            raise ValueError("Trip counts or totals do not reconcile")
        cur.execute("""
            INSERT INTO taxi_lineage SELECT 'facts', source_sha256 FROM taxi_snapshot
            ON CONFLICT (layer) DO UPDATE SET source_sha256 = excluded.source_sha256
        """)
