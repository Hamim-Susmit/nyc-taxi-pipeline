from pathlib import Path
import os
from unittest.mock import patch
import pandas as pd
import psycopg2
import pytest
from scripts.ingest_raw_data import COLUMNS, run_ingest
from scripts.transform_staging import run_transform
from scripts.build_analytics import run_analytics


def test_snapshot(monkeypatch):
    monkeypatch.setenv('TAXI_MONTH', '2024-02')
    frame = pd.DataFrame([['2024-02-01 10:00', '2024-02-01 10:10', 1.0, 3, 10, 12, 2]], columns=COLUMNS)
    with psycopg2.connect(os.environ["TEST_DB_URL"]) as conn, conn.cursor() as cur:
        cur.execute(Path('sql/create_tables.sql').read_text())
    with patch('scripts.ingest_raw_data.requests.get') as get:
        get.return_value.iter_content.return_value = [frame.to_parquet(index=False)]
        run_ingest()
        assert '2024-02.parquet' in get.call_args.args[0]
        frame['passenger_count'] = 1.5
        get.return_value.iter_content.return_value = [frame.to_parquet(index=False)]
        with pytest.raises((ValueError, TypeError)):
            run_ingest()
    run_transform()
    run_analytics()
    with psycopg2.connect(os.environ["TEST_DB_URL"]) as conn, conn.cursor() as cur:
        cur.execute("SELECT total_trips, total_revenue FROM fact_trips_daily")
        assert cur.fetchall() == [(1, 12)]


def test_quality_and_rollback(monkeypatch):
    monkeypatch.setenv("TAXI_MONTH", "2024-01")
    rows = [
        ["2024-01-31 23:55", "2024-02-01 00:15", None, 3, 10, 13, 1],
        ["2024-01-01 10:00", "2024-01-01 09:59", 1, 1, 1, 1, 0],
        ["2024-02-01 00:00", "2024-02-01 00:10", 1, 1, 1, 1, 0],
        ["2024-01-01 10:00", "2024-01-01 10:10", 1, 1, 1, None, 0],
        ["2024-01-01 10:00", "2024-01-01 10:10", 1, 0, 1, 1, 0],
    ]
    with psycopg2.connect(os.environ["TEST_DB_URL"]) as conn, conn.cursor() as cur:
        cur.execute(Path("sql/create_tables.sql").read_text())
    with patch("scripts.ingest_raw_data.requests.get") as get:
        get.return_value.iter_content.return_value = [pd.DataFrame(rows, columns=COLUMNS).to_parquet(index=False)]
        run_ingest()
        run_transform()
        run_analytics()
        from scripts.audit_snapshot import audit
        audit()
        get.return_value.iter_content.return_value = [pd.DataFrame(rows[1:] + [rows[1]], columns=COLUMNS).to_parquet(index=False)]
        run_ingest()
        with pytest.raises(ValueError, match="No valid trips"):
            run_transform()
        with pytest.raises(ValueError, match="Stale staging"):
            run_analytics()
        with pytest.raises(ValueError, match="Stale snapshot"):
            audit()
    with psycopg2.connect(os.environ["TEST_DB_URL"]) as conn, conn.cursor() as cur:
        cur.execute("SELECT reason, rows_count FROM taxi_quality")
        assert dict(cur.fetchall()) == dict(accepted=1, invalid_time=1, outside_month=1,
                                             invalid_amount=1, invalid_distance=1)
        cur.execute("SELECT hour, trips, share_pct FROM taxi_peak_hours")
        assert cur.fetchall() == [(23, 1, 100)]
