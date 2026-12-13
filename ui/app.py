"""Chicago Crash Insights: Streamlit dashboard on top of the dbt marts in BigQuery."""
import os

import altair as alt
import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from google.cloud import bigquery

load_dotenv()

PROJECT_ID = os.environ["GCP_PROJECT_ID"]
MARTS = f"`{PROJECT_ID}.crash_marts`"
# Periods end at the newest day in the data (not "today"), so the page stays meaningful
# when the pipeline has not run for a few days. The newest day itself is still incomplete.
END = f"(select max(crash_date) from {MARTS}.agg_crashes_daily)"
WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]  # BigQuery: 1 = Sunday


@st.cache_resource
def get_client() -> bigquery.Client:
    return bigquery.Client(project=PROJECT_ID, location="europe-west3")


# Cache results for an hour: the data changes once a day, every query costs at least 10 MB
@st.cache_data(ttl=3600)
def query(sql: str) -> pd.DataFrame:
    return get_client().query(sql).to_dataframe()


def change(current: int, previous: int) -> str | None:
    if not previous:
        return None
    return f"{(current - previous) / previous:+.0%} vs. previous week"


st.set_page_config(page_title="Chicago Crash Insights", page_icon="🚦", layout="wide")
st.title("🚦 Chicago Crash Insights")

# --- Data status --------------------------------------------------------------
status = query(f"select max(crash_date) as last_day from {MARTS}.agg_crashes_daily")
updated = get_client().get_table(f"{PROJECT_ID}.crash_marts.fct_crashes").modified
st.caption(
    f"Complete data until {status.last_day[0] - pd.Timedelta(days=1):%d.%m.%Y} (Chicago time) · "
    f"last pipeline run {updated:%d.%m.%Y %H:%M} UTC"
)

# --- KPI tiles: last 7 complete days vs. the 7 days before ---------------------
kpis = query(f"""
    select
        sum(if(crash_date >= date_sub({END}, interval 7 day), num_crashes, 0))    as crashes,
        sum(if(crash_date <  date_sub({END}, interval 7 day), num_crashes, 0))    as crashes_prev,
        sum(if(crash_date >= date_sub({END}, interval 7 day), num_injured, 0))    as injured,
        sum(if(crash_date <  date_sub({END}, interval 7 day), num_injured, 0))    as injured_prev,
        sum(if(crash_date >= date_sub({END}, interval 7 day), num_fatalities, 0)) as fatalities,
        sum(if(crash_date <  date_sub({END}, interval 7 day), num_fatalities, 0)) as fatalities_prev
    from {MARTS}.agg_crashes_daily
    where crash_date >= date_sub({END}, interval 14 day)
      and crash_date < {END}
""").iloc[0]

st.subheader("Last 7 complete days")
c1, c2, c3 = st.columns(3)
for col, label, key in [(c1, "Crashes", "crashes"), (c2, "Injured", "injured"), (c3, "Killed", "fatalities")]:
    col.metric(label, f"{int(kpis[key]):,}", change(kpis[key], kpis[f"{key}_prev"]), delta_color="inverse")
st.caption("Recent days can still grow because of late reports.")

# --- Trend ---------------------------------------------------------------------
st.subheader("Crashes per day (last 12 months)")
daily = query(f"""
    select crash_date, num_crashes, num_crashes_with_injury
    from {MARTS}.agg_crashes_daily
    where crash_date >= date_sub({END}, interval 365 day) and crash_date < {END}
    order by crash_date
""")
st.line_chart(
    daily.rename(columns={"num_crashes": "All crashes", "num_crashes_with_injury": "With injuries"}),
    x="crash_date",
    y=["All crashes", "With injuries"],
)

left, right = st.columns(2)

# --- Heatmap weekday x hour ----------------------------------------------------
with left:
    st.subheader("When do crashes happen?")
    heat = query(f"""
        select crash_day_of_week, crash_hour, count(*) as crashes
        from {MARTS}.fct_crashes
        where crash_date >= date_sub({END}, interval 365 day)
        group by 1, 2
    """)
    heat["weekday"] = heat.crash_day_of_week.map(lambda d: WEEKDAYS[d - 1])
    chart = (
        alt.Chart(heat)
        .mark_rect()
        .encode(
            x=alt.X("weekday:O", sort=WEEKDAYS[1:] + WEEKDAYS[:1], title=None),
            y=alt.Y("crash_hour:O", title="Hour (Chicago time)"),
            color=alt.Color("crashes:Q", title="Crashes", scale=alt.Scale(scheme="orangered")),
            tooltip=["weekday", "crash_hour", "crashes"],
        )
        .properties(height=480)
    )
    st.altair_chart(chart, width="stretch")
    st.caption("Last 12 months, local time in Chicago.")

# --- Map -----------------------------------------------------------------------
with right:
    st.subheader("Crashes in the last 7 days")
    points = query(f"""
        select latitude, longitude, has_injury
        from {MARTS}.fct_crashes
        where crash_date >= date_sub({END}, interval 7 day)
          and latitude is not null and longitude is not null
    """)
    points["color"] = points.has_injury.fillna(False).map({True: "#d62728", False: "#1f77b4"})
    st.map(points, latitude="latitude", longitude="longitude", color="color", size=25, height=480)
    st.caption("🔴 with injuries · 🔵 without injuries")

st.divider()
st.caption(
    "Data: City of Chicago Data Portal (Traffic Crashes) · Map: © OpenStreetMap contributors · "
    "Pipeline: Cloud Run → GCS → BigQuery → dbt → Airflow"
)
