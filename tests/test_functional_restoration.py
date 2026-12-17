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
                c.execute("SELECT band,trips,charges,timed_trips,timed_seconds FROM fact_trip_mix ORDER BY band")
                assert c.fetchall() == [(1,1,12,1,600),(2,1,25,1,600)]


def test_feature_boundaries():
    with psycopg2.connect(os.environ["TEST_DB_URL"]) as conn, conn.cursor() as c:
        c.execute(Path("sql/create_tables.sql").read_text())
        c.execute("TRUNCATE stg_taxi_trips")
        c.execute("""
            INSERT INTO stg_taxi_trips
            SELECT '2024-01-01', timestamp '2024-01-01' + duration, 1, miles, 2, 3, 0
            FROM (VALUES (0.5, interval '3 hours'), (1, interval '3 hours 1 second'),
                         (3, interval '1 minute'), (5, interval '2 minutes'),
                         (10, interval '5 minutes')) v(miles, duration)
        """)
        c.execute("SELECT band, seconds <= 10800 FROM trip_features ORDER BY band")
        assert c.fetchall() == [(0,True),(1,False),(2,True),(3,True),(4,True)]
        conn.rollback()
