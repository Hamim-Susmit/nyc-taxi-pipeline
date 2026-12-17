"""Independent reconciliation from the original TLC Parquet file, plus portable exports."""
from datetime import date
from hashlib import sha256
import json
from pathlib import Path

import duckdb

source = Path("trips.parquet")
report = json.loads(Path("report.json").read_text())
assert sha256(source.read_bytes()).hexdigest() == report["sha256"]
db = duckdb.connect()
db.execute("SET threads=2")
db.execute("""
    CREATE TABLE mix AS
    WITH rows AS (
        SELECT tpep_pickup_datetime::DATE AS service_date,
               (trip_distance >= 1)::INT + (trip_distance >= 3)::INT +
               (trip_distance >= 5)::INT + (trip_distance >= 10)::INT AS band,
               epoch(tpep_dropoff_datetime - tpep_pickup_datetime) AS seconds,
               total_amount
        FROM read_parquet('trips.parquet')
        WHERE tpep_pickup_datetime >= '2024-01-01' AND tpep_pickup_datetime < '2024-02-01'
          AND tpep_dropoff_datetime > tpep_pickup_datetime
          AND isfinite(trip_distance) AND trip_distance > 0
          AND isfinite(fare_amount) AND fare_amount >= 0
          AND isfinite(total_amount) AND total_amount >= 0
    )
    SELECT service_date, band, count(*) AS trips, round(sum(total_amount)*100)::BIGINT AS cents,
           count(*) FILTER (WHERE seconds <= 10800) AS timed,
           coalesce(sum(seconds) FILTER (WHERE seconds <= 10800),0) AS seconds
    FROM rows GROUP BY 1,2
""")
days = json.loads(Path("days.json").read_text())
expected = sorted((date.fromisoformat(day["date"]), b["band"], b["trips"], b["cents"],
                   b["timed"], b["seconds"]) for day in days for b in day["bands"])
actual = db.execute("SELECT * FROM mix ORDER BY 1,2").fetchall()
assert actual == expected and len(actual) > 0
db.execute("COPY (SELECT * FROM mix ORDER BY 1,2) TO 'trip_mix.parquet' (FORMAT PARQUET)")
print("Verified groups", len(actual))
print("Mix totals", db.execute("""
    SELECT band, sum(trips), sum(cents), sum(trips-timed), round(sum(seconds)/sum(timed)/60,2)
    FROM mix GROUP BY 1 ORDER BY 1
""").fetchall())
for name, predicate in [("Weekdays", "<6"), ("Weekends", ">=6")]:
    print(name, "duration", db.execute(f"""
        SELECT round(sum(seconds)/sum(timed)/60,2) FROM mix WHERE isodow(service_date){predicate}
    """).fetchone())
html = Path("dashboard/index.html").read_text()
payload = json.dumps(days, separators=(",", ":"))
assert "<" not in payload
html = html.replace("fetch('/days')", "Promise.resolve({ok:true,json:()=>" + payload + "})")
html = html.replace("Reload for the latest snapshot.", "Offline January 2024 snapshot.")
Path("taxi-explorer.html").write_text(html)
