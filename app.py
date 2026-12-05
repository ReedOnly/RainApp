"""RainApp web page: pick a year, a date range and stations, and see total precipitation.

Run with:  streamlit run app.py
"""
import os
from datetime import date, timedelta

import pandas as pd
import streamlit as st

import rainapp

st.set_page_config(page_title="RainApp", page_icon="🌧️", layout="centered")
st.title("🌧️ RainApp")
st.caption("Total precipitation for places in Norway, from the Frost API at frost.met.no")


def get_client_id():
    """Client ID from the environment, Streamlit secrets, or typed in the sidebar."""
    env = os.environ.get("FROST_CLIENT_ID", "").strip()
    if env:
        return env
    try:
        secret = st.secrets.get("FROST_CLIENT_ID", "")
    except Exception:  # no secrets.toml
        secret = ""
    if secret:
        return secret
    return st.sidebar.text_input(
        "Frost client ID",
        type="password",
        help="Get a free client ID at https://frost.met.no/auth/requestCredentials.html",
    ).strip()


@st.cache_data(ttl=3600, show_spinner="Fetching data from frost.met.no…")
def load(client_id, stations, start, end):
    # Frost's interval end is exclusive, so ask for one day more to include `end`.
    return rainapp.fetch_daily_precipitation(client_id, list(stations), start, end + timedelta(days=1))


client_id = get_client_id()

today = date.today()
year = st.selectbox("Year", list(range(today.year, 1949, -1)), index=0)

year_start = date(year, 1, 1)
year_end = min(date(year, 12, 31), today)
picked = st.date_input(
    "Date range",
    value=(year_start, year_end),
    min_value=year_start,
    max_value=year_end,
    format="DD.MM.YYYY",
    key=f"range-{year}",  # reset the range when the year changes
)

chosen = st.multiselect(
    "Stations",
    options=list(rainapp.STATIONS),
    default=list(rainapp.STATIONS),
    format_func=lambda sid: f"{rainapp.STATIONS[sid]} ({sid})",
)
extra = st.text_input(
    "Other station IDs (optional)",
    placeholder="e.g. SN90450, SN44560",
    help="Find station IDs at https://seklima.met.no/stations/",
)
extra_ids = [s.strip().upper() for s in extra.replace(";", ",").split(",") if s.strip()]
stations = list(dict.fromkeys(chosen + extra_ids))

if not (isinstance(picked, (tuple, list)) and len(picked) == 2):
    st.info("Pick an end date for the range.")
    st.stop()
start, end = picked
if not stations:
    st.info("Pick at least one station.")
    st.stop()
if not client_id:
    st.warning("Add your Frost client ID in the sidebar (or set FROST_CLIENT_ID) to load data.")
    st.stop()

try:
    df = load(client_id, tuple(stations), start, end)
except RuntimeError as e:
    st.error(str(e))
    st.stop()


def name(sid):
    return rainapp.STATIONS.get(sid, sid)


totals = df.groupby("station")["value"].agg(["sum", "count"]).reindex(stations)
summary = pd.DataFrame(
    {
        "Place": [name(s) for s in stations],
        "Station": stations,
        "Total (mm)": totals["sum"].fillna(0).to_numpy(),
        "Days with data": totals["count"].fillna(0).astype(int).to_numpy(),
    }
).sort_values("Total (mm)", ascending=False)

n_days = (end - start).days + 1
st.subheader(f"Precipitation {start:%d.%m.%Y} – {end:%d.%m.%Y}")
st.dataframe(
    summary,
    hide_index=True,
    width="stretch",
    column_config={"Total (mm)": st.column_config.NumberColumn(format="%.0f")},
)
if (summary["Days with data"] < n_days).any():
    st.caption(
        f"The range has {n_days} days. Stations with fewer days of data have gaps, so their totals are too low."
    )

st.bar_chart(summary.set_index("Place")["Total (mm)"], horizontal=True)

cum = rainapp.cumulative_by_station(df)
if not cum.empty:
    st.subheader("Accumulated over the range")
    cum.columns = [name(c) for c in cum.columns]
    st.line_chart(cum)
