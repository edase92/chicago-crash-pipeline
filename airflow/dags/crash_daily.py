from airflow.sdk import dag, task, CronTriggerTimetable
from airflow.providers.google.cloud.operators.cloud_run import CloudRunExecuteJobOperator
from airflow.providers.google.cloud.operators.bigquery import BigQueryInsertJobOperator
import requests
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

# Set Vars
BASE_URL = "https://data.cityofchicago.org/api/views/"
DATASETS = {"crashes": "85ca-t3if", "vehicles": "68nd-jvt3", "people": "u6pd-qa9d"}
CHICAGO = ZoneInfo("America/Chicago")
BUCKET = "crash-raw-ch-1"
# rowsUpdatedAt is set before the new rows are queryable: wait this long after the last update
SETTLE_TIME = timedelta(minutes=30)


@dag(
    dag_id="crash_daily",
    schedule=CronTriggerTimetable("0 8 * * *", timezone="America/Chicago"),
    start_date=datetime(2026, 11, 1, tzinfo=timezone.utc),
    catchup=False,
    tags=["crash"]
)
def crash_daily():

    # Sensor: returns True if all datasets are updated today and the last update has settled
    @task.sensor(
        poke_interval=600,
        timeout=8 * 60 * 60,
        mode="reschedule"
    )
    def wait_for_source_updates() -> bool:

        rows_updated = []

        # Get UpdatedAt Values from all Datasets
        for name, dataset_id in DATASETS.items():
            # Potential API problems: try again at the next poke instead of failing the run
            try:
                response = requests.get(f"{BASE_URL}{dataset_id}.json", timeout=60)
                response.raise_for_status()
                updated_at = datetime.fromtimestamp(response.json()["rowsUpdatedAt"], tz=timezone.utc)
            except (requests.RequestException, ValueError, KeyError) as e:
                print(f"Could not get update time for {name}, retrying at next poke: {e!r}")
                return False

            rows_updated.append(updated_at)

            print(f"{name} was last updated at {updated_at}")

        # 1. All datasets updated today (Chicago time)
        oldest = min(rows_updated).astimezone(CHICAGO).date()
        today = datetime.now(CHICAGO).date()
        all_updated_today = oldest == today

        # 2. Last update long enough ago, so the new rows are queryable
        since_last_update = datetime.now(timezone.utc) - max(rows_updated)
        settled = since_last_update >= SETTLE_TIME

        print(f"Oldest: {oldest}, Today: {today}, last update {since_last_update} ago (need {SETTLE_TIME})")
        return all_updated_today and settled

    # Execute Cloud Run Job: Extract to GCS
    extract = CloudRunExecuteJobOperator(
        task_id="extract",
        project_id=os.environ["GCP_PROJECT_ID"],
        region="europe-west3",
        job_name="crash-extractor",
        deferrable=True,
        timeout_seconds=3600
    )

    wait_for_source_updates() >> extract

    # Execute Cloud Run Job: Transform with dbt
    transform = CloudRunExecuteJobOperator(
        task_id="transform",
        project_id=os.environ["GCP_PROJECT_ID"],
        region="europe-west3",
        job_name="crash-dbt",
        deferrable=True,
        timeout_seconds=1800
    )

    # Load each table in BigQuery
    for table in DATASETS:

        load = BigQueryInsertJobOperator(
            task_id=f"load_{table}",
            location="europe-west3",
            deferrable=True,
            configuration={
                "load": {
                    "sourceUris": [f"gs://{BUCKET}/{table}/*"],
                    "sourceFormat": "PARQUET",
                    "destinationTable": {
                        "projectId": os.environ["GCP_PROJECT_ID"],
                        "datasetId": "crash_raw",
                        "tableId": table
                    },
                    "writeDisposition": "WRITE_TRUNCATE",
                    "hivePartitioningOptions": {
                        "mode": "AUTO",
                        "sourceUriPrefix": f"gs://{BUCKET}/{table}/"
                    },
                    "timePartitioning": {
                        "type": "DAY",
                        "field": "dt"
                    }
                }
            }
        )

        extract >> load >> transform

crash_daily()