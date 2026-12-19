"""Stateless financial analysis and synthetic Swagger scenarios."""

import json
from typing import Annotated

from fastapi import APIRouter, Body

from ..config import DATA_DIR
from ..finance_schemas import FinanceRequest
from ..routing_schemas import OptimizeRequest
from ..schemas import ValidationErrorResponse
from ..services.finance import analyze
from ..services.weather import resolve_plan
from ..weather_schemas import FinanceInput, FinanceResult
from .demo import DEMO

router = APIRouter(tags=["Finance"])


def finance_examples() -> dict:
    data = json.loads((DATA_DIR / "finance_scenarios.json").read_text(encoding="utf-8"))
    routing = DEMO.model_dump(include=set(OptimizeRequest.model_fields))
    routing.update(speed_kmh=20, road_distance_factor=1.2, solver_time_limit_seconds=3)
    examples = {}
    for key, scenario in data["scenarios"].items():
        payload = data["defaults"] | scenario.get("finance", {})
        payload["routing"] = routing | scenario.get("routing", {})
        FinanceRequest.model_validate(payload)
        examples[key] = {
            "summary": scenario["summary"],
            "description": data["description"],
            "value": payload,
        }
    return examples


@router.post(
    "/finance/analyze", response_model=FinanceResult,
    responses={422: {"model": ValidationErrorResponse, "description": "Invalid request"}},
)
def analyze_finances(
    request: Annotated[FinanceInput, Body(openapi_examples=finance_examples())],
) -> FinanceResult:
    """Plan INR spending and routes together. Use synthetic donations only. Nothing is stored."""
    data, context = resolve_plan(request)
    return FinanceResult(
        **analyze(data).model_dump(),
        temperature_context=context if request.routing.weather else None,
    )
