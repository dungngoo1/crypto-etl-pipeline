from datetime import datetime, timedelta, timezone

from airflow import DAG
from airflow.operators.bash import BashOperator

DBT = "cd /opt/airflow/dbt_project && /opt/dbt/bin/dbt"

with DAG(
    dag_id="crypto_medallion_elt_pipeline",
    default_args={"owner": "dungngo", "retries": 2, "retry_delay": timedelta(minutes=2),
                  "retry_exponential_backoff": True, "max_retry_delay": timedelta(minutes=15),
                  "email_on_failure": False, "email_on_retry": False},
    description="All Binance spot tickers: Bronze -> Silver -> Gold -> tested GA -> Streamlit",
    schedule_interval="@hourly",
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    catchup=False, max_active_runs=1,
    tags=["crypto", "medallion", "dbt", "postgres", "ga"],
) as dag:
    ingest = BashOperator(
        task_id="extract_and_load_bronze",
        bash_command='python /opt/airflow/scripts/ingest_market_data.py --batch-id "$BATCH_ID" --batch-timestamp "$BATCH_TIMESTAMP"',
        env={"BATCH_ID": "{{ run_id }}", "BATCH_TIMESTAMP": "{{ data_interval_end.isoformat() }}"},
        append_env=True,
    )
    # dbt_project is bind-mounted from the host and may not be writable by the
    # container's airflow user (uid 50000), so dbt logs/artifacts must go to
    # the airflow_logs volume instead of ./logs and ./target in the project.
    dbt_run_dir = "{{ '/opt/airflow/logs/dbt/' ~ (run_id | replace(':', '_') | replace('+', '_')) }}"
    freshness = BashOperator(
        task_id="source_freshness",
        bash_command=(
            f'{DBT} source freshness --profiles-dir . '
            '--log-path "$DBT_LOG_DIR" --target-path "$DBT_ARTIFACTS_DIR"'
        ),
        env={"DBT_LOG_DIR": dbt_run_dir + "/freshness_logs", "DBT_ARTIFACTS_DIR": dbt_run_dir + "/freshness_target"},
        append_env=True,
    )
    build = BashOperator(
        task_id="build_and_test_medallion",
        bash_command=(
            f'{DBT} build --profiles-dir . --log-path "$DBT_LOG_DIR" '
            '--target-path "$DBT_ARTIFACTS_DIR" --vars "$BATCH_VARS"'
        ),
        env={
            "DBT_LOG_DIR": dbt_run_dir + "/build_logs",
            "DBT_ARTIFACTS_DIR": dbt_run_dir + "/build_target",
            "BATCH_VARS": '{{ {"batch_id": run_id} | tojson }}',
        },
        append_env=True,
    )
    publish = BashOperator(
        task_id="publish_ga",
        bash_command='python /opt/airflow/scripts/publish_ga.py --batch-id "$BATCH_ID"',
        env={"BATCH_ID": "{{ run_id }}"}, append_env=True,
    )
    ingest >> freshness >> build >> publish
