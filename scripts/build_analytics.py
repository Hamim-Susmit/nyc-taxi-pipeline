import psycopg2
import os

def run_analytics():
    conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST"),
        dbname=os.getenv("POSTGRES_DB"),
        user=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD")
    )
    cur = conn.cursor()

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

    conn.commit()
    cur.close()
    conn.close()
    print("Analytics built.")
