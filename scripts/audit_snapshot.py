"""Read-only checks for a complete monthly snapshot."""
import json
import os
from contextlib import closing
import psycopg2


def audit():
    with closing(psycopg2.connect(
        host=os.environ["POSTGRES_HOST"], dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"], password=os.environ["POSTGRES_PASSWORD"]
    )) as conn, conn, conn.cursor() as cur:
        cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        cur.execute("SELECT month_start, source_sha256, raw_rows FROM taxi_snapshot")
        month, digest, raw = cur.fetchone()
        cur.execute("SELECT layer, source_sha256 FROM taxi_lineage")
        if dict(cur.fetchall()) != {"staging": digest, "facts": digest}:
            raise ValueError("Stale snapshot lineage")
        cur.execute("SELECT reason, rows_count FROM taxi_quality ORDER BY reason")
        quality = dict(cur.fetchall())
        cur.execute("SELECT count(*) FROM raw_taxi_trips")
        if cur.fetchone()[0] != raw or sum(quality.values()) != raw:
            raise ValueError("Raw/quality mismatch")
        cur.execute("""
            SELECT date, total_trips, total_revenue FROM fact_trips_daily ORDER BY date
        """)
        daily = cur.fetchall()
        cur.execute("""
            SELECT tpep_pickup_datetime::date, count(*), sum(total_amount)
            FROM stg_taxi_trips GROUP BY 1 ORDER BY 1
        """)
        if not daily or daily != cur.fetchall() or any(d.replace(day=1) != month for d, _, _ in daily):
            raise ValueError("Daily breakdown mismatch")
        cur.execute("""
            SELECT date, hour, total_trips FROM fact_trips_hourly ORDER BY date, hour
        """)
        hourly = cur.fetchall()
        cur.execute("""
            SELECT tpep_pickup_datetime::date, extract(hour from tpep_pickup_datetime), count(*)
            FROM stg_taxi_trips GROUP BY 1,2 ORDER BY 1,2
        """)
        if hourly != cur.fetchall() or sum(t for _, _, t in hourly) != quality["accepted"]:
            raise ValueError("Hourly breakdown mismatch")
        cur.execute("SELECT hour, trips, share_pct FROM taxi_peak_hours ORDER BY demand_rank, hour")
        report = dict(month=month, sha256=digest, raw=raw, quality=quality,
                      days=len(daily), hours=len(hourly), total_amount=sum(r[2] for r in daily),
                      demand=cur.fetchall())
        print(json.dumps(report, default=str, sort_keys=True))


if __name__ == "__main__":
    audit()
