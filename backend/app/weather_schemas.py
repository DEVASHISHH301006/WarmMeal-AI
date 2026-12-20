"""HTTP weather selection, provenance and disruption comparison types."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, field_validator, model_validator

from .finance_schemas import FinanceRequest, FinanceResponse
from .routing_schemas import OptimizeRequest, OptimizeResponse
from .schemas import (
    ApiModel, CurveRequest, CurveResponse, PredictionRequest, PredictionResponse, TemperatureC,
)

Latitude = Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
Longitude = Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]
AirTemperature = Annotated[float, Field(ge=-100, le=70)]
FORECAST_HOURS = 24


class Coordinates(ApiModel):
    latitude: Latitude
    longitude: Longitude


class CurrentWeather(ApiModel):
    temperature_c: AirTemperature
    apparent_temperature_c: TemperatureC
    relative_humidity_pct: float = Field(ge=0, le=100)
    wind_speed_kmh: float = Field(ge=0)
    weather_code: int = Field(ge=0, le=99)


class ForecastPoint(ApiModel):
    time: datetime
    temperature_c: AirTemperature


class WeatherResponse(Coordinates):
    source: Literal["Open-Meteo"] = "Open-Meteo"
    fetch_status: Literal["fresh", "cached"]
    timezone: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_+./-]+$")
    observed_at: datetime
    fetched_at: datetime
    current: CurrentWeather
    hourly: list[ForecastPoint] = Field(min_length=FORECAST_HOURS, max_length=FORECAST_HOURS)
    warnings: list[str]

    @field_validator("timezone")
    @classmethod
    def known_zone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("Unknown weather timezone.") from exc
        return value


class WeatherError(ApiModel):
    code: Literal["weather_timeout", "weather_unavailable", "invalid_weather"]
    detail: str


class Manual(ApiModel):
    source: Literal["manual"]


class Live(Coordinates):
    source: Literal["live"]
    fallback_temp_c: TemperatureC | None = None


class DemoFallback(ApiModel):
    source: Literal["demo_fallback"]
    temperature_c: TemperatureC


WeatherChoice = Annotated[Manual | Live | DemoFallback, Field(discriminator="source")]


class AmbientInput(ApiModel):
    """Only the HTTP boundary can carry an unresolved temperature."""

    ambient_temp_c: TemperatureC | None = None
    weather: WeatherChoice | None = None

    @model_validator(mode="after")
    def validate_source(self) -> Self:
        manual = self.weather is None or isinstance(self.weather, Manual)
        if manual and self.ambient_temp_c is None:
            raise ValueError("Manual mode requires ambient_temp_c.")
        if not manual and self.ambient_temp_c is not None:
            raise ValueError("Remove ambient_temp_c before selecting live or demo weather.")
        return self


class PredictionInput(AmbientInput, PredictionRequest):
    pass


class CurveInput(AmbientInput, CurveRequest):
    pass


class OptimizeInput(AmbientInput, OptimizeRequest):
    pass


class FinanceInput(FinanceRequest):
    routing: OptimizeInput


class TemperatureContext(ApiModel):
    source: Literal["manual", "live", "cached", "demo_fallback"]
    resolved_at: datetime
    ambient_temp_c: TemperatureC
    weather: WeatherResponse | None
    warnings: list[str]
    assumption: str = (
        "The model holds air temperature constant throughout the trip. "
        "Apparent temperature, wind, humidity and hourly forecasts do not affect cooling."
    )


class WithContext(ApiModel):
    # Preserve the exact old JSON shape, including all pre-existing nullable fields.
    temperature_context: TemperatureContext | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


class PredictionResult(PredictionResponse, WithContext):
    pass


class CurveResult(CurveResponse, WithContext):
    pass


class OptimizeResult(OptimizeResponse, WithContext):
    pass


class FinanceResult(FinanceResponse, WithContext):
    pass


class DisruptionRequest(ApiModel):
    plan: FinanceInput
    scenario_temperatures_c: list[TemperatureC] = Field(min_length=1, max_length=3)


class PlanSummary(ApiModel):
    ambient_temp_c: float
    service_status: Literal["full", "partial", "none"]
    solution_source: Literal["ortools", "baseline_fallback"]
    optimality_proven: bool
    delivered_meals: int
    unserved_meals: int
    high_priority_meals_delivered: int
    deadline_minutes_by_vehicle: dict[str, float | None]
    arrival_temp_c_by_shelter: dict[str, float]
    minimum_arrival_temp_c: float | None
    transport_cost_inr: Decimal
    total_expenditure_inr: Decimal
    cost_per_delivered_meal_inr: Decimal | None


class DisruptionDelta(ApiModel):
    delivered_meals: int
    unserved_meals: int
    high_priority_meals_delivered: int
    newly_served: list[str]
    no_longer_served: list[str]
    deadline_minutes_by_vehicle: dict[str, float | None]
    arrival_temp_c_by_shelter: dict[str, float]
    minimum_arrival_temp_c: float | None
    transport_cost_inr: Decimal
    total_expenditure_inr: Decimal
    cost_per_delivered_meal_inr: Decimal | None


class Scenario(ApiModel):
    source: Literal["hypothetical"] = "hypothetical"
    plan: PlanSummary
    delta: DisruptionDelta


class DisruptionResponse(ApiModel):
    temperature_context: TemperatureContext
    reference: PlanSummary
    scenarios: list[Scenario]
    note: str = (
        "Deltas are scenario minus reference. Arrival changes include any route changes. "
        "Compare cost differences alongside coverage and priority."
    )
