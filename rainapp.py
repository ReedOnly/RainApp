"""Year-to-date precipitation for a set of Norwegian weather stations.

Data comes from the Frost API (https://frost.met.no). Set your Frost client ID
in the FROST_CLIENT_ID environment variable before running.

Usage:
    FROST_CLIENT_ID=... python rainapp.py
"""

import os
import sys
from datetime import date

import pandas as pd
import requests

ENDPOINT = "https://frost.met.no/observations/v0.jsonld"

# The single source of truth for which stations are fetched and shown.
STATIONS = {
    "SN50540": "Bergen (Florida)",
    "SN18700": "Oslo (Blindern)",
    "SN68050": "Trondheim (Lade)",
    "SN58060": "Reed (E39)",
    "SN58070": "Sandane",
    "SN38140": "Grimstad (Landvik)",
}


def get_client_id():
    client_id = os.environ.get("FROST_CLIENT_ID", "").strip()
    if not client_id:
        raise RuntimeError(
            "FROST_CLIENT_ID is not set. Get a client ID at "
            "https://frost.met.no/auth/requestCredentials.html and export it."
        )
    return client_id


def fetch_daily_precipitation(client_id, stations=STATIONS, start=None, end=None):
    """Fetch daily precipitation sums and return them as a DataFrame.

    Defaults to 1 January of the current year up to today.
    """
    today = date.today()
    start = start or date(today.year, 1, 1)
    end = end or today
    params = {
        "sources": ",".join(stations),
        "elements": "sum(precipitation_amount P1D)",
        "referencetime": f"{start.isoformat()}/{end.isoformat()}",
        "timeoffsets": "default",
    }
    try:
        r = requests.get(ENDPOINT, params, auth=(client_id, ""), timeout=60)
    except requests.RequestException as e:
        raise RuntimeError(f"Could not reach Frost: {e}") from e
    if r.status_code != 200:
        try:
            err = r.json()["error"]
            detail = f"{err.get('message')} ({err.get('reason')})"
        except (ValueError, KeyError):
            detail = r.text[:200]
        raise RuntimeError(f"Frost returned {r.status_code}: {detail}")

    rows = []
    for item in r.json()["data"]:
        for obs in item["observations"]:
            rows.append(
                {
                    # Frost returns ids like "SN50540:0"; keep the station part.
                    "station": item["sourceId"].split(":")[0],
                    "referenceTime": item["referenceTime"],
                    **obs,
                }
            )
    df = pd.DataFrame(rows, columns=["station", "referenceTime", "elementId", "value", "unit"])
    df["referenceTime"] = pd.to_datetime(df["referenceTime"])
    return df


def total_by_station(df, stations=STATIONS):
    """Sum precipitation per station. Stations with no data get NaN."""
    totals = df.groupby("station")["value"].sum()
    return pd.Series({name: totals.get(sid) for sid, name in stations.items()}, name="mm")


def cumulative_by_station(df):
    """Running total of precipitation per station: one column per station id, one row per day."""
    if df.empty:
        return pd.DataFrame()
    daily = df.assign(day=df["referenceTime"].dt.date)
    wide = daily.pivot_table(index="day", columns="station", values="value", aggfunc="sum")
    return wide.fillna(0).cumsum()


def format_report(totals, until=None):
    until = until or date.today()
    lines = [f"Rain this year until {until.isoformat()}", "Place:                mm:", "-" * 26]
    for name, mm in totals.items():
        value = "no data" if pd.isna(mm) else f"{mm:.0f}"
        lines.append(f"{name:20}  {value}")
    return "\n".join(lines)


def main():
    try:
        df = fetch_daily_precipitation(get_client_id())
    except RuntimeError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    print(format_report(total_by_station(df)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
