"""Open-Meteo lookup and controlled comparisons of weather scenarios."""

from typing import Annotated

from fastapi import APIRouter, Body, Query

from ..schemas import ValidationErrorResponse
from ..services import weather
from ..services.disruption import compare_weather
from ..weather_schemas import (
    Coordinates, DisruptionRequest, DisruptionResponse, Latitude, Longitude, WeatherResponse,
)
from .finance import finance_examples

router = APIRouter(
    prefix="/weather",
    tags=["Weather"],
    responses={422: {"model": ValidationErrorResponse, "description": "Invalid request"}},
)


@router.get("", response_model=WeatherResponse)
def current_weather(
    latitude: Annotated[Latitude, Query(examples=[28.6304])],
    longitude: Annotated[Longitude, Query(examples=[77.2177])],
) -> WeatherResponse:
    """Get Open-Meteo current conditions and 24 hourly temperatures for one point."""
    return weather.weather_service.get(Coordinates(latitude=latitude, longitude=longitude))


@router.post("/compare", response_model=DisruptionResponse)
def compare(
    request: Annotated[DisruptionRequest, Body(openapi_examples={
        "winter": {
            "summary": "Synthetic winter reference, severe cold and a custom temperature",
            "value": {"plan": finance_examples()["A"]["value"], "scenario_temperatures_c": [-10, 0]},
        },
    })],
) -> DisruptionResponse:
    """Recalculate the same financial plan at up to three hypothetical temperatures."""
    return compare_weather(request)
