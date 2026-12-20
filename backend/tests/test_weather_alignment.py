"""Regression cases for Open-Meteo's fractional-offset hourly display grid."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app.services.weather import _parse
from app.weather_schemas import Coordinates

POINT = Coordinates(latitude=27.7172, longitude=85.324)
FETCHED_AT = datetime(2026, 12, 19, 18, 31, 43, tzinfo=UTC)


def load_capture(city):
    # Open-Meteo, https://open-meteo.com/, CC BY 4.0. Captured with the
    # service's normal forecast parameters and no manual weather overrides.
    path = Path(__file__).parent / "fixtures" / f"open_meteo_{city}.json"
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def response():
    return load_capture("kathmandu")


def test_delhi_midnight_capture_is_fresh_despite_previous_day_forecast_start():
    data = load_capture("delhi")
    point = Coordinates(latitude=28.6304, longitude=77.2177)
    fetched = datetime(2026, 12, 19, 18, 45, 22, tzinfo=UTC)
    report = _parse(data, point, fetched)
    assert report.timezone == "Asia/Kolkata"
    assert report.fetched_at - report.observed_at == timedelta(seconds=22)
    assert report.observed_at - report.hourly[0].time == timedelta(minutes=75)
    assert report.current.temperature_c == data["current"]["temperature_2m"]
    assert [p.time.timestamp() for p in report.hourly] == data["hourly"]["time"]
    assert [p.temperature_c for p in report.hourly] == data["hourly"]["temperature_2m"]


def test_live_kathmandu_capture_preserves_unix_times(response):
    # Real Open-Meteo response. The observation is 103 seconds old even though
    # the first forecast point is 75 minutes before it.
    report = _parse(response, POINT, FETCHED_AT)
    assert report.observed_at == datetime(2026, 12, 19, 18, 30, tzinfo=UTC)
    assert report.hourly[0].time == datetime(2026, 12, 19, 17, 15, tzinfo=UTC)
    assert report.current.temperature_c == response["current"]["temperature_2m"]
    assert [p.time.timestamp() for p in report.hourly] == response["hourly"]["time"]
    assert [p.temperature_c for p in report.hourly] == response["hourly"]["temperature_2m"]


@pytest.mark.parametrize("field,value", [
    ("timezone", "Asia/Kolkata"),
    ("utc_offset_seconds", 19800),
    ("utc_offset_seconds", None),
])
def test_longer_gap_requires_matching_zone_and_offset(response, field, value):
    response[field] = value
    with pytest.raises(ValueError, match="Misaligned"):
        _parse(response, POINT, FETCHED_AT)


@pytest.mark.parametrize("shift", [-3600, -60, 60, 10800])
def test_unrelated_or_shifted_hourly_series_rejected(response, shift):
    response["hourly"]["time"] = [t + shift for t in response["hourly"]["time"]]
    with pytest.raises(ValueError, match="Misaligned"):
        _parse(response, POINT, FETCHED_AT)


def test_missing_hour_on_fractional_grid_rejected(response):
    response["hourly"]["time"][5] += 3600
    with pytest.raises(ValueError, match="Misaligned"):
        _parse(response, POINT, FETCHED_AT)


@pytest.mark.parametrize("age_seconds", [-301, 3600])
def test_fractional_forecast_does_not_relax_current_freshness(response, age_seconds):
    observed = datetime.fromtimestamp(response["current"]["time"], UTC)
    with pytest.raises(ValueError, match="outside the current window"):
        _parse(response, POINT, observed + timedelta(seconds=age_seconds))
