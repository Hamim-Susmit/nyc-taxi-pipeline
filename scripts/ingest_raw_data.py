import pandas as pd
import requests
import psycopg2
import os

def run_ingest():
    url = "https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-01.parquet"
    file_path = "/opt/airflow/data/yellow_tripdata_2024-01.parquet"

    print("Downloading dataset...")
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    os.makedirs(os.path.dirname(file_path), exist_ok=True)
    with open(file_path, "wb") as output:
        output.write(r.content)

    df = pd.read_parquet(file_path)
    conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST"),
        dbname=os.getenv("POSTGRES_DB"),
        user=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD")
    )
    cur = conn.cursor()
    cur.execute("TRUNCATE raw_taxi_trips")

    for _, row in df.iterrows():
        cur.execute("""
            INSERT INTO raw_taxi_trips VALUES (%s,%s,%s,%s,%s,%s,%s)
        """, (
            row.tpep_pickup_datetime,
            row.tpep_dropoff_datetime,
            row.passenger_count,
            row.trip_distance,
            row.fare_amount,
            row.total_amount,
            row.tip_amount
        ))

    conn.commit()
    cur.close()
    conn.close()
    print("Ingest complete.")
