"""Incremental monthly aggregates. Files are published atomically after validation."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from hashlib import sha256
from pathlib import Path
import argparse
import json
import subprocess

import duckdb

ROOT = Path("warehouse")
ROOT.mkdir(exist_ok=True)
TLC = "https://d37ci6vzurychx.cloudfront.net"


def download(url, path):
    subprocess.run(["curl", "-fsSL", "--retry", "3", "--max-time", "180",
                    url, "-o", str(path)], check=True)


def month_load(month, refresh=False):
    start = date.fromisoformat(month + "-01")
    if start.strftime("%Y-%m") != month:
        raise ValueError(month)
    dest = ROOT / (month + ".parquet")
    if dest.exists() and not refresh:
        duckdb.connect().execute("SELECT count(*) FROM read_parquet(?)", [str(dest)]).fetchone()
        return "cached"
    raw = Path("source-" + month + ".parquet")
    download(f"{TLC}/trip-data/yellow_tripdata_{month}.parquet", raw)
    digest = sha256(raw.read_bytes()).hexdigest()
    con = duckdb.connect(config={"threads": 2})
    con.execute(f"""
        CREATE TABLE grouped_trips AS
        SELECT tpep_pickup_datetime::DATE service_date, PULocationID::INT pu,
               DOLocationID::INT dest, count(*)::BIGINT trips,
               sum(total_amount::DECIMAL(18,2))::DECIMAL(18,2) charges,
               '{digest}' source_hash
        FROM read_parquet('{raw}')
        WHERE tpep_pickup_datetime >= DATE '{start}'
          AND tpep_pickup_datetime < DATE '{start}' + INTERVAL 1 MONTH
          AND tpep_dropoff_datetime > tpep_pickup_datetime
          AND isfinite(trip_distance) AND trip_distance > 0
          AND isfinite(fare_amount) AND fare_amount >= 0
          AND isfinite(total_amount) AND total_amount >= 0
        GROUP BY 1,2,3
    """)
    days, trips = con.execute("SELECT count(distinct service_date), sum(trips) FROM grouped_trips").fetchone()
    import calendar
    if days != calendar.monthrange(start.year, start.month)[1] or trips <= 0:
        raise ValueError("Missing days in " + month)
    tmp = dest.with_suffix(".partial")
    con.execute(f"COPY (SELECT * FROM grouped_trips ORDER BY 1,2,3) TO '{tmp}' (FORMAT PARQUET)")
    tmp.replace(dest)
    print(month, trips, digest, flush=True)
    return "loaded"


def context():
    download(TLC + "/misc/taxi_zones.zip", "zones.zip")
    download("https://www.ncei.noaa.gov/data/global-historical-climatology-network-daily/access/2024/USW00094728.csv", "weather.csv")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--month", help="Load a single TLC partition, YYYY-MM")
    args = parser.parse_args()
    if args.month:
        month_load(args.month, args.refresh)
    else:
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(lambda i: month_load(f"2024-{i:02}", args.refresh), range(1, 13)))
        assert month_load("2024-01") == "cached"
        context()
