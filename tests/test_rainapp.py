from datetime import date
from unittest import mock

import pandas as pd
import pytest

import rainapp


def _obs(source, day, value):
    return {
        "sourceId": f"{source}:0",
        "referenceTime": f"2026-01-{day:02d}T06:00:00.000Z",
        "observations": [{"elementId": "sum(precipitation_amount P1D)", "value": value, "unit": "mm"}],
    }


def test_missing_client_id(monkeypatch):
    monkeypatch.delenv("FROST_CLIENT_ID", raising=False)
    with pytest.raises(RuntimeError, match="FROST_CLIENT_ID"):
        rainapp.get_client_id()


def test_fetch_uses_current_year_and_all_stations():
    resp = mock.Mock(status_code=200)
    resp.json.return_value = {"data": [_obs("SN50540", 1, 10.0), _obs("SN50540", 2, 4.5), _obs("SN58060", 2, 7.0)]}
    with mock.patch("rainapp.requests.get", return_value=resp) as get:
        df = rainapp.fetch_daily_precipitation("id")
    params = get.call_args.args[1]
    today = date.today()
    assert params["referencetime"] == f"{today.year}-01-01/{today.isoformat()}"
    assert params["sources"].split(",") == list(rainapp.STATIONS)

    totals = rainapp.total_by_station(df)
    assert totals["Bergen (Florida)"] == 14.5
    assert totals["Reed (E39)"] == 7.0
    assert totals.isna().sum() == len(rainapp.STATIONS) - 2


def test_error_response_is_reported():
    resp = mock.Mock(status_code=401)
    resp.json.return_value = {"error": {"message": "Unauthorized", "reason": "bad id"}}
    with mock.patch("rainapp.requests.get", return_value=resp):
        with pytest.raises(RuntimeError, match="401"):
            rainapp.fetch_daily_precipitation("id")


def test_cumulative_by_station():
    df = pd.DataFrame(
        {
            "station": ["SN50540", "SN50540", "SN18700"],
            "referenceTime": pd.to_datetime(["2026-01-01T06:00Z", "2026-01-02T06:00Z", "2026-01-01T06:00Z"]),
            "value": [10.0, 5.5, 2.0],
        }
    )
    cum = rainapp.cumulative_by_station(df)
    assert cum.loc[date(2026, 1, 2), "SN50540"] == 15.5
    assert cum.loc[date(2026, 1, 2), "SN18700"] == 2.0
