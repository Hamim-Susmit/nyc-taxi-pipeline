"""Stream one TLC month and replace the raw snapshot only after successful validation."""
from contextlib import closing
from io import StringIO
import hashlib
import os
import re
from tempfile import TemporaryFile

import psycopg2
import pyarrow.parquet as pq
import requests

COLUMNS = ['tpep_pickup_datetime', 'tpep_dropoff_datetime', 'passenger_count',
           'trip_distance', 'fare_amount', 'total_amount', 'tip_amount']


def run_ingest():
    month = os.getenv("TAXI_MONTH", "2024-01")
    if not re.fullmatch(r"20[0-9]{2}-(0[1-9]|1[0-2])", month):
        raise ValueError("TAXI_MONTH must be YYYY-MM")
    url = f"https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_{month}.parquet"
    digest = hashlib.sha256()
    with TemporaryFile() as source:
        with closing(requests.get(url, timeout=120, stream=True)) as response:
            response.raise_for_status()
            for block in response.iter_content(1024 * 1024):
                digest.update(block)
                source.write(block)
        source.seek(0)
        parquet = pq.ParquetFile(source)
        missing = set(COLUMNS) - set(parquet.schema_arrow.names)
        if missing or not parquet.metadata.num_rows:
            raise ValueError(f"Empty or incomplete trip data. Missing columns {sorted(missing)}")
        with closing(psycopg2.connect(
            host=os.getenv("POSTGRES_HOST"), dbname=os.getenv("POSTGRES_DB"),
            user=os.getenv("POSTGRES_USER"), password=os.getenv("POSTGRES_PASSWORD")
        )) as conn, conn, conn.cursor() as cur:
            cur.execute("TRUNCATE raw_taxi_trips")
            count = 0
            for batch in parquet.iter_batches(batch_size=50000, columns=COLUMNS):
                frame = batch.to_pandas()[COLUMNS]
                frame["passenger_count"] = frame["passenger_count"].astype("Int64")
                data = StringIO()
                frame.to_csv(data, header=False, index=False)
                data.seek(0)
                cur.copy_expert("COPY raw_taxi_trips FROM STDIN WITH (FORMAT CSV)", data)
                count += len(frame)
            if count != parquet.metadata.num_rows:
                raise ValueError("Incomplete import")
            cur.execute("""
                INSERT INTO taxi_snapshot (singleton, month_start, source_sha256, raw_rows)
                VALUES (true, %s, %s, %s)
                ON CONFLICT (singleton) DO UPDATE SET month_start=excluded.month_start,
                    source_sha256=excluded.source_sha256, raw_rows=excluded.raw_rows
            """, (month + "-01", digest.hexdigest(), count))
    print(f"Imported {count} rows for {month}")
