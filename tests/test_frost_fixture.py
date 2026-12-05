"""Tests that run rainapp against saved Frost API responses in tests/fixtures/."""
import json
from datetime import date
from pathlib import Path
from unittest import mock

import pandas as pd
import pytest

import rainapp

FIXTURES = Path(__file__).parent / "fixtures"
START, END = date(2022, 1, 1), date(2022, 1, 3)


def frost_response(name, status_code=200):
    resp = mock.Mock(status_code=status_code)
    resp.json.return_value = json.loads((FIXTURES / name).read_text())
    return resp


@pytest.fixture
def df():
    with mock.patch("rainapp.requests.get", return_value=frost_response("observations_ok.json")):
        return rainapp.fetch_daily_precipitation("id", start=START, end=END)


def test_request_parameters():
    with mock.patch("rainapp.requests.get", return_value=frost_response("observations_ok.json")) as get:
        rainapp.fetch_daily_precipitation("my-id", start=START, end=END)
    url, params = get.call_args.args
    assert url == rainapp.ENDPOINT
    assert params["referencetime"] == "2022-01-01/2022-01-03"
    assert params["elements"] == "sum(precipitation_amount P1D)"
    assert get.call_args.kwargs["auth"] == ("my-id", "")


def test_fixture_is_flattened_to_one_row_per_observation(df):
    assert len(df) == 18
    assert set(df["station"]) == set(rainapp.STATIONS)
    assert set(df["unit"]) == {"mm"}
    assert str(df["referenceTime"].dt.tz) == "UTC"


def test_totals_from_fixture(df):
    totals = rainapp.total_by_station(df)
    assert totals.to_dict() == pytest.approx(
        {
            "Bergen (Florida)": 42.5,
            "Oslo (Blindern)": 4.7,
            "Trondheim (Lade)": 7.0,
            "Reed (E39)": 30.0,
            "Sandane": 17.0,
            "Grimstad (Landvik)": 9.0,
        }
    )


def test_station_without_data_is_reported_as_no_data(df):
    stations = {**rainapp.STATIONS, "SN99999": "Nowhere"}
    totals = rainapp.total_by_station(df, stations)
    assert pd.isna(totals["Nowhere"])
    assert "Nowhere               no data" in rainapp.format_report(totals, until=END)


def test_report_from_fixture(df):
    report = rainapp.format_report(rainapp.total_by_station(df), until=END)
    lines = report.splitlines()
    assert lines[0] == "Rain this year until 2022-01-03"
    assert "Bergen (Florida)      42" in lines
    assert "Reed (E39)            30" in lines


def test_frost_error_response_is_reported():
    with mock.patch("rainapp.requests.get", return_value=frost_response("observations_error.json", 412)):
        with pytest.raises(RuntimeError, match="412: No time series found"):
            rainapp.fetch_daily_precipitation("id", start=START, end=END)
