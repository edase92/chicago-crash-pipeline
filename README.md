# Chicago Crash Pipeline

End-to-end data pipeline for every traffic crash reported in Chicago since 2018
(~1 million crashes, ~2 million vehicles/units, ~2 million people), from the open
data API to a dashboard. Built on Google Cloud for a few cents per month.

```
Chicago Data Portal ──► extractor ──► GCS ──► BigQuery ──► dbt ──► marts ──► Streamlit
(Socrata API)           Cloud Run     Parquet  crash_raw     staging          dashboard
crashes, vehicles,      Job           dt=…     (partitioned) + marts
people                  └──────────────── Airflow DAG (daily) ────────────────┘
```

## What it does

| Step | Tool | Details |
|---|---|---|
| Wait for new data | Airflow sensor | Polls `rowsUpdatedAt` of all three datasets; starts when all were updated today **and** the last update is ≥ 30 min old (new rows become queryable with a delay) |
| Extract | Python on **Cloud Run Jobs** | Reloads the last 10 days (late reports), writes one Parquet file per table and day to GCS: `<table>/dt=YYYY-MM-DD/data.parquet` |
| Load | BigQuery load jobs | GCS → `crash_raw`, hive-partitioned by `dt`, `WRITE_TRUNCATE` (free and idempotent) |
| Transform | **dbt** (v2, `dbt-oss`) on Cloud Run Jobs | `staging` views (types, time zones, cleaning) → `marts`: `fct_crashes`, `fct_vehicles`, `fct_people` (incremental, `insert_overwrite` of the last 10 days) and `agg_crashes_daily`; 26 tests |
| Orchestrate | **Airflow 3** (Docker Compose, LocalExecutor) | DAG `crash_daily`, 08:00 America/Chicago: sensor → extract → 3 loads → dbt |
| Show | **Streamlit** | KPIs (last 7 days vs. week before), daily trend, weekday × hour heatmap, map of recent crashes |

## Engineering highlights

- **Idempotent per day**: every run replaces whole days/partitions; running twice gives the same result.
- **Least-privilege IAM, no key files**: separate service accounts for extractor, dbt, Airflow and CI. Airflow impersonates its service account through local ADC; GitHub Actions authenticates via **Workload Identity Federation**. Rights are granted per bucket, dataset and job where possible.
- **CI/CD (GitHub Actions)**: pytest for the extractor, `dbt parse` for the dbt project, Docker builds on every PR; images pushed to Artifact Registry after merge to `main`.
- **Data quality caught by tests**: `relationships` tests detected that `rowsUpdatedAt` is set before rows are queryable; `accepted_values` and casts surfaced values that only appear in older history (`EQUESTRIAN` units, integers sent as `'2.0'`).
- **Cost-aware**: Cloud Run and BigQuery stay within the free tier; dbt image ships only the BigQuery driver (595 MB instead of 1.2 GB); dashboard queries are cached for an hour.

## Repository

```
extractor/   Python extractor (Dockerfile, tests)
dbt/         dbt project (staging, marts, macros, tests, Dockerfile)
airflow/     docker-compose.yaml and the crash_daily DAG
ui/          Streamlit dashboard
.github/     CI workflow
```

## Run it yourself

Prerequisites: a GCP project, `gcloud` logged in with Application Default Credentials, Python 3.11, Docker.

```bash
# dashboard (reads the marts in BigQuery)
pip install -r ui/requirements.txt
GCP_PROJECT_ID=<your-project> streamlit run ui/app.py

# dbt (dev target writes to dataset crash_dev)
cd dbt && echo "GCP_PROJECT_ID=<your-project>" > .env && dbt build

# Airflow (needs airflow/.env with AIRFLOW_UID, FERNET_KEY, GCP_PROJECT_ID)
cd airflow && docker compose up airflow-init && docker compose up -d
```

The GCS bucket, BigQuery datasets (`crash_raw`, `crash_staging`, `crash_marts`), Cloud Run jobs and service accounts were created with `gcloud`/`bq`; they are not (yet) managed as code.

## Limitations

- Airflow runs locally and only schedules while the machine is on; the 10-day lookback catches up after short pauses.
- Job images are updated manually after CI pushes them.
- Citywide data starts in September 2017; the history here starts on 2018-01-01.

## Data

Traffic Crashes (Crashes, Vehicles, People) from the [City of Chicago Data Portal](https://data.cityofchicago.org/).
Map tiles © OpenStreetMap contributors.
