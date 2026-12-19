"""Thermal-aware routing and reproducible, explicitly synthetic Swagger inputs."""

import json
from typing import Annotated

from fastapi import APIRouter, Body

from ..config import DATA_DIR
from ..routing_schemas import OptimizeRequest, OptimizeResponse
from ..schemas import ValidationErrorResponse
from ..services.optimizer import optimize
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
    "/optimize", response_model=OptimizeResponse,
    responses={422: {"model": ValidationErrorResponse, "description": "Invalid request"}},
)
def plan_routes(
    request: Annotated[OptimizeRequest, Body(openapi_examples=_examples())],
) -> OptimizeResponse:
    """Compare whole-shelter routes with a feasible nearest-neighbour baseline."""
    return optimize(request)
