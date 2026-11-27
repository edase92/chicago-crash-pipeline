import requests
import json
import os
import pyarrow as pa
import pyarrow.parquet as pq
import time
from zoneinfo import ZoneInfo
from dotenv import load_dotenv
from datetime import date, datetime, timedelta
from google.cloud import storage

load_dotenv()

# Load Dotenv Variables
base_url = os.environ["BASE_URL"]
bucket_name = os.environ["BUCKET"]

# Map Datasets 
DATASETS={"crashes": os.environ["CRASHES"], "vehicles": os.environ["VEHICLES"], "people": os.environ["PEOPLE"]}

# Lookback Window
LOOKBACK_DAYS = 10

def get_days() -> list[date]:

    # Load Start and End Date from Env
    start = os.environ.get("START_DATE")
    end = os.environ.get("END_DATE")

    # Evaluate Start and End Date
    if start and end:
        first, last = date.fromisoformat(start), date.fromisoformat(end)
    elif start or end:
        raise ValueError("Set both START_DATE and END_DATE, or neither")
    else:
        last = datetime.now(ZoneInfo("America/Chicago")).date()
        first = last - timedelta(days=LOOKBACK_DAYS - 1)

    # Create List of Days between Start and Date
    days = []
    day = first
    while day <= last:
        days.append(day)
        day += timedelta(days=1)

    return days

# Extract Data
def extract(path: str, day: date) -> tuple[list[dict], list[str]]:

    # Parameter for Get Request
    next_day = day + timedelta(days=1)
    params = {
        "$where": f"crash_date >= '{day}T00:00:00' and crash_date < '{next_day}T00:00:00'", 
        "$order": ":id", 
        "$limit": 50000
    }

    # Get Request
    response = requests.get(f"{base_url}{path}.json", params=params, timeout=60)
    # Handle Request Error
    response.raise_for_status()
    # Get Column Names
    columns = json.loads(response.headers["X-SODA2-Fields"])

    # Return Responses
    return response.json(), columns

# Write Data to GCS Bucket
def write_to_gcs(bucket_name: str, table: str, day: date, rows: list[dict], columns: list[str]):

    # Init Client & Set Bucket Path
    storage_client = storage.Client()
    gcs_bucket = storage_client.bucket(bucket_name)
    blob = gcs_bucket.blob(f"{table}/dt={day}/data.parquet")

    # Convert Location Rows from Dict to String
    for row in rows:
        if "location" in row:
            row["location"] = json.dumps(row["location"])

    # Create Schema
    schema = pa.schema([(c, pa.string()) for c in columns])
    data = pa.Table.from_pylist(rows, schema=schema)

    # Create Sink for Data
    buffer = pa.BufferOutputStream()
    pq.write_table(data, buffer)
    parquet_bytes = buffer.getvalue().to_pybytes()

    # Upload to Cloud Storage Bucket Folder
    blob.upload_from_string(parquet_bytes, content_type="application/octet-stream")


if __name__ == "__main__":
    for day in get_days():
        for table, path in DATASETS.items():
            rows, columns = extract(path, day)
            write_to_gcs(bucket_name, table, day, rows, columns)
            print(f"Uploaded {table}, {day}: {len(rows)} rows, {len(columns)} columns") 
        time.sleep(1)