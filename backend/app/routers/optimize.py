"""Thermal-aware routing and reproducible, explicitly synthetic Swagger inputs."""

import json
from typing import Annotated

from fastapi import APIRouter, Body

from ..config import DATA_DIR
from ..routing_schemas import OptimizeRequest
from ..schemas import ValidationErrorResponse
from ..services.optimizer import optimize
from ..services.weather import resolve_request
from ..weather_schemas import OptimizeInput, OptimizeResult
from .demo import DEMO

router = APIRouter(tags=["Routing"])


def _examples() -> dict:
    scenarios = json.loads((DATA_DIR / "routing_scenarios.json").read_text(encoding="utf-8"))
    examples = {}
    for key, scenario in scenarios.items():
        payload = DEMO.model_dump(include=set(OptimizeRequest.model_fields))
        payload.update(speed_kmh=20, road_distance_factor=1.2, solver_time_limit_seconds=3)
        payload.update(scenario["parameters"])
        for vehicle in payload["vehicles"]:
            vehicle.update(scenario.get("vehicles", {}).get(vehicle["id"], {}))
        OptimizeRequest.model_validate(payload)
        examples[key] = {
            "summary": scenario["summary"],
            "description": "Fictional sites and illustrative operating assumptions.",
            "value": payload,
        }
    return examples


@router.post(
    "/optimize", response_model=OptimizeResult,
    responses={422: {"model": ValidationErrorResponse, "description": "Invalid request"}},
)
def plan_routes(
    request: Annotated[OptimizeInput, Body(openapi_examples=_examples())],
) -> OptimizeResult:
    """Compare whole-shelter routes with a feasible nearest-neighbour baseline."""
    data, context = resolve_request(request, OptimizeRequest)
    return OptimizeResult(
        **optimize(data).model_dump(), temperature_context=context if request.weather else None
    )
