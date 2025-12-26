import psycopg2
import os

def run_transform():
    conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST"),
        dbname=os.getenv("POSTGRES_DB"),
        user=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD")
    )
    cur = conn.cursor()
    cur.execute("TRUNCATE stg_taxi_trips")
    cur.execute("""
        INSERT INTO stg_taxi_trips
        SELECT * FROM raw_taxi_trips
        WHERE fare_amount >= 0
        AND trip_distance > 0
    """)
    conn.commit()
    cur.close()
    conn.close()
    print("Transform complete.")
