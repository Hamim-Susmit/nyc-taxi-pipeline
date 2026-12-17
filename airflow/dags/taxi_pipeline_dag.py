from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta
import sys
sys.path.insert(0, "/opt/airflow/scripts")

from ingest_raw_data import run_ingest
from transform_staging import run_transform
from audit_snapshot import audit
from build_analytics import run_analytics

default_args = {
    "owner": "data-engineering",
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    "nyc_taxi_pipeline",
    start_date=datetime(2024,1,1),
    schedule_interval="@daily",
    catchup=False,
    max_active_runs=1,
    default_args=default_args
) as dag:

    ingest = PythonOperator(
        task_id="ingest_raw_data",
        python_callable=run_ingest,
    )

    transform = PythonOperator(
        task_id="transform_staging",
        python_callable=run_transform,
    )

    analytics = PythonOperator(
        task_id="build_analytics",
        python_callable=run_analytics,
    )

    verify = PythonOperator(task_id="verify_snapshot", python_callable=audit)
    ingest >> transform >> analytics >> verify
