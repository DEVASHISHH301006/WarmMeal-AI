"""Open-Meteo adapter and the single temperature selection point for all planners."""

from collections import OrderedDict
from datetime import UTC, datetime, timedelta
from threading import Lock
from time import monotonic, sleep
from typing import TypeVar
from zoneinfo import ZoneInfo

import httpx

from ..config import WEATHER_CACHE_TTL_SECONDS
from ..finance_schemas import FinanceRequest
from ..routing_schemas import OptimizeRequest
from ..schemas import ApiModel
from ..weather_schemas import (
    FORECAST_HOURS, AmbientInput, Coordinates, CurrentWeather, DemoFallback, FinanceInput,
    ForecastPoint, Live, TemperatureContext, WeatherError, WeatherResponse,
)

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
CURRENT_UNITS = {
    "temperature_2m": "°C", "apparent_temperature": "°C", "relative_humidity_2m": "%",
    "wind_speed_10m": "km/h", "weather_code": "wmo code",
}
WMO_CODES = {
    0, 1, 2, 3, 45, 48, 51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 71, 73, 75, 77,
    80, 81, 82, 85, 86, 95, 96, 99,
}
MAX_AGE = timedelta(hours=1)
CACHE_SIZE = 128


class WeatherUnavailable(Exception):
    """A safe public error without provider payloads, URLs or exception details."""

    def __init__(self, error: WeatherError):
        super().__init__(error.detail)
        self.error = error


def _utc_time(value: int) -> datetime:
    if type(value) is not int:
        raise ValueError("Expected integer Unix seconds.")
    return datetime.fromtimestamp(value, UTC)


def _valid_forecast_start(first: datetime, observed: datetime, data: dict) -> bool:
    if abs(first - observed) <= timedelta(hours=1):
        return True

    # Open-Meteo aligns forecast_hours using whole hours, then labels the grid
    # with the full local offset. In UTC+05:30 the :45 observation can therefore
    # be 75 minutes after the first label. Verify that exact grid, without
    # shifting the returned Unix times or widening the observation age limit.
    offset = data.get("utc_offset_seconds")
    if type(offset) is not int or not 0 < offset <= 14 * 3600:
        return False
    if observed.astimezone(ZoneInfo(data["timezone"])).utcoffset() != timedelta(seconds=offset):
        return False
    utc_hour = observed.replace(minute=0, second=0, microsecond=0)
    return first == utc_hour - timedelta(seconds=offset % 3600)


def _parse(data: dict, point: Coordinates, now: datetime) -> WeatherResponse:
    current, hourly = data["current"], data["hourly"]
    units = data["current_units"]
    if any(units[key] != unit for key, unit in CURRENT_UNITS.items()):
        raise ValueError("Unexpected current weather units.")
    if (units["time"] != "unixtime" or data["hourly_units"]["time"] != "unixtime"
            or data["hourly_units"]["temperature_2m"] != "°C"):
        raise ValueError("Unexpected time or forecast units.")
    if current["weather_code"] not in WMO_CODES:
        raise ValueError("Unknown weather code.")
    observed = _utc_time(current["time"])
    if not -timedelta(minutes=5) <= now - observed < MAX_AGE:
        raise ValueError("Weather timestamp outside the current window.")
    times, temperatures = hourly["time"], hourly["temperature_2m"]
    if not isinstance(times, list) or not isinstance(temperatures, list):
        raise ValueError("Expected hourly arrays.")
    if len(times) != FORECAST_HOURS or len(temperatures) != FORECAST_HOURS:
        raise ValueError("Incomplete forecast.")
    points = [
        ForecastPoint(time=_utc_time(t), temperature_c=temp)
        for t, temp in zip(times, temperatures, strict=True)
    ]
    hour = timedelta(hours=1)
    if not _valid_forecast_start(points[0].time, observed, data) or any(
        b.time - a.time != hour for a, b in zip(points, points[1:])
    ):
        raise ValueError("Misaligned hourly forecast.")
    return WeatherResponse(
        latitude=point.latitude, longitude=point.longitude,
        timezone=data["timezone"], observed_at=observed, fetched_at=now, fetch_status="fresh",
        current=CurrentWeather(
            temperature_c=current["temperature_2m"],
            apparent_temperature_c=current["apparent_temperature"],
            relative_humidity_pct=current["relative_humidity_2m"],
            wind_speed_kmh=current["wind_speed_10m"], weather_code=current["weather_code"],
        ),
        hourly=points, warnings=[],
    )


def _fetch(point: Coordinates) -> WeatherResponse:
    params = {
        "latitude": point.latitude, "longitude": point.longitude,
        "current": ",".join(CURRENT_UNITS), "hourly": "temperature_2m",
        "forecast_hours": FORECAST_HOURS, "timezone": "auto", "timeformat": "unixtime",
        "temperature_unit": "celsius", "wind_speed_unit": "kmh",
    }
    for attempt in range(2):
        try:
            response = httpx.get(FORECAST_URL, params=params, timeout=httpx.Timeout(4, connect=2))
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            if not attempt and exc.response.status_code in (408, 500, 502, 503, 504):
                sleep(0.2)
                continue
            break
        except httpx.RequestError as exc:
            if not attempt:
                sleep(0.2)
                continue
            if isinstance(exc, httpx.TimeoutException):
                raise WeatherUnavailable(WeatherError(
                    code="weather_timeout", detail="Open-Meteo timed out. Retry or use manual mode."
                )) from exc
            break
        try:
            return _parse(response.json(), point, datetime.now(UTC))
        except (KeyError, TypeError, ValueError, OverflowError, OSError) as exc:
            raise WeatherUnavailable(WeatherError(
                code="invalid_weather",
                detail="Open-Meteo returned invalid, incomplete or outdated weather.",
            )) from exc
    raise WeatherUnavailable(WeatherError(
        code="weather_unavailable", detail="Open-Meteo is unavailable. Retry or use manual mode."
    ))


class WeatherService:
    """Bounded per-process cache. Network I/O never holds the cache lock."""

    def __init__(self, ttl_seconds: int = WEATHER_CACHE_TTL_SECONDS):
        self.ttl = ttl_seconds
        self._cache: OrderedDict[tuple[float, float], tuple[float, WeatherResponse]] = OrderedDict()
        self._lock = Lock()

    def get(self, point: Coordinates) -> WeatherResponse:
        key = (point.latitude, point.longitude)
        with self._lock:
            if key in self._cache:
                expires, snapshot = self._cache[key]
                if monotonic() < expires and datetime.now(UTC) - snapshot.observed_at < MAX_AGE:
                    self._cache.move_to_end(key)
                    return snapshot.model_copy(update={
                        "fetch_status": "cached",
                        "warnings": ["Cached Open-Meteo data. Check observed_at and fetched_at."],
                    }, deep=True)
                del self._cache[key]
        result = _fetch(point)
        if self.ttl:
            with self._lock:
                self._cache[key] = (monotonic() + self.ttl, result.model_copy(deep=True))
                self._cache.move_to_end(key)
                if len(self._cache) > CACHE_SIZE:
                    self._cache.popitem(last=False)
        return result


weather_service = WeatherService()


def resolve_temperature(request: AmbientInput) -> TemperatureContext:
    choice = request.weather
    weather = None
    warnings = []
    if isinstance(choice, Live):
        try:
            weather = weather_service.get(choice)
        except WeatherUnavailable as exc:
            if choice.fallback_temp_c is None:
                raise
            source, ambient = "demo_fallback", choice.fallback_temp_c
            warnings.append(f"{exc.error.detail} Using the requested demonstration temperature.")
        else:
            source = "cached" if weather.fetch_status == "cached" else "live"
            ambient = weather.current.temperature_c
            warnings.extend(weather.warnings)
    elif isinstance(choice, DemoFallback):
        source, ambient = "demo_fallback", choice.temperature_c
        warnings.append("Demonstration temperature selected. No weather was requested.")
    else:
        source, ambient = "manual", request.ambient_temp_c
    return TemperatureContext(
        source=source, resolved_at=datetime.now(UTC), ambient_temp_c=ambient,
        weather=weather, warnings=warnings,
    )


RequestModel = TypeVar("RequestModel", bound=ApiModel)


def resolve_request(
    request: AmbientInput, model: type[RequestModel],
) -> tuple[RequestModel, TemperatureContext]:
    """Pass concrete numeric inputs through the original model before any calculations."""
    context = resolve_temperature(request)
    fields = request.model_dump(exclude={"weather"})
    fields["ambient_temp_c"] = context.ambient_temp_c
    return model.model_validate(fields), context


def resolve_plan(plan: FinanceInput) -> tuple[FinanceRequest, TemperatureContext]:
    routing, context = resolve_request(plan.routing, OptimizeRequest)
    return plan.model_copy(update={"routing": routing}), context
