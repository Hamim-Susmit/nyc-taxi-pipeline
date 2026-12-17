import os
from pathlib import Path
import psycopg2
from scripts.transform_staging import run_transform
from scripts.build_analytics import run_analytics

def test_pipeline(monkeypatch):
    monkeypatch.setenv("TAXI_MONTH", "2024-01")
    with psycopg2.connect(os.environ["TEST_DB_URL"]) as conn:
        with conn.cursor() as c:
            c.execute(Path("sql/create_tables.sql").read_text())
            c.execute("TRUNCATE raw_taxi_trips")
            c.execute("""INSERT INTO taxi_snapshot VALUES (true, '2024-01-01', 'fixture', 3)
                         ON CONFLICT (singleton) DO UPDATE SET month_start=excluded.month_start,
                         source_sha256=excluded.source_sha256, raw_rows=excluded.raw_rows""")
            c.execute("""INSERT INTO raw_taxi_trips VALUES
            ('2024-01-01 10:00','2024-01-01 10:10',1,2,10,12,2),
            ('2024-01-01 10:30','2024-01-01 10:40',1,3,20,25,5),
            ('2024-01-01 11:00','2024-01-01 11:10',1,0,10,12,2)""")
    for _ in range(2):
        run_transform()
        run_analytics()
        with psycopg2.connect(os.environ["TEST_DB_URL"]) as conn:
            with conn.cursor() as c:
                c.execute("SELECT total_trips,total_revenue FROM fact_trips_daily")
                assert c.fetchall()==[(2,37)]
                c.execute("SELECT hour,total_trips FROM fact_trips_hourly")
                assert c.fetchall()==[(10,2)]
