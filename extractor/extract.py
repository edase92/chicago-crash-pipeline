import requests
import json
from pathlib import Path
import pyarrow as pa
import pyarrow.parquet as pq
from datetime import date, timedelta

BASE_URL = "https://data.cityofchicago.org/resource/"

CRASHES = "85ca-t3if"
VEHICLES = "68nd-jvt3"
PEOPLE = "u6pd-qa9d"

RAW_DIR = Path(__file__).parent.parent / "data" / "raw"
DATASETS = {"crashes": CRASHES, "vehicles": VEHICLES, "people": PEOPLE}

def extract(path: str, day: date) -> tuple[list[dict], list[str]]:
    next_day = day + timedelta(days=1)
    params = {
        "$where": f"crash_date >= '{day}T00:00:00' and crash_date < '{next_day}T00:00:00'", 
        "$order": ":id", 
        "$limit": 50000
    }
    response = requests.get(f"{BASE_URL}{path}.json", params=params, timeout=60)
    response.raise_for_status()
    columns = json.loads(response.headers["X-SODA2-Fields"])
    return response.json(), columns

def save(table: str, day: date, rows: list[dict], columns: list[str]):
    for row in rows:
        if "location" in row:
            row["location"] = json.dumps(row["location"])
    schema = pa.schema([(c, pa.string()) for c in columns])
    data = pa.Table.from_pylist(rows, schema=schema)

    folder = RAW_DIR / table / f"dt={day}"
    folder.mkdir(parents=True, exist_ok=True)
    pq.write_table(data, folder / "data.parquet")


if __name__ == "__main__":
    day = date.today() - timedelta(days=2)
    for table, path in DATASETS.items():
        rows, columns = extract(path, day)
        save(table, day, rows, columns)
        print(table, day, len(rows), "Rows,", len(columns), "Columns") 