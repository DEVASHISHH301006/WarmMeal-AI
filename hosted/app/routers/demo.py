"""Read and validate the small, fictional demo once when the app loads."""

import json

from fastapi import APIRouter

from ..config import DATA_DIR, INSULATION_COEFFICIENTS
from ..schemas import DemoResponse

router = APIRouter(tags=["Demo"])

DEMO = DemoResponse(
    **json.loads((DATA_DIR / "demo_shelters.json").read_text(encoding="utf-8")),
    vehicles=json.loads((DATA_DIR / "demo_vehicles.json").read_text(encoding="utf-8")),
    insulation_coefficients_per_minute=INSULATION_COEFFICIENTS,
)


@router.get("/demo", response_model=DemoResponse)
def get_demo() -> DemoResponse:
    """Return the synthetic winter scenario, including illustrative insulation presets."""
    return DEMO
