"""Local configuration. Resolve paths relative to this package, not the shell."""

import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BACKEND_DIR / "data"
load_dotenv(BACKEND_DIR / ".env")

APP_VERSION = "0.4.0"
WEATHER_CACHE_TTL_SECONDS = int(os.getenv("WARMMEAL_WEATHER_CACHE_TTL_SECONDS", "300"))
if WEATHER_CACHE_TTL_SECONDS < 0:
    raise ValueError("WARMMEAL_WEATHER_CACHE_TTL_SECONDS must be nonnegative.")
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "WARMMEAL_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]

InsulationType = Literal["basic_box", "insulated_box", "thermal_carrier"]
DEFAULT_INSULATION: InsulationType = "insulated_box"

# Illustrative assumptions in inverse minutes. Replace with measured values
# after calibrating for the container, contents and operating conditions.
INSULATION_COEFFICIENTS: dict[InsulationType, float] = {
    "basic_box": 0.012,
    "insulated_box": 0.007,
    "thermal_carrier": 0.004,
}
MODEL_NOTE = (
    "Insulation presets are illustrative assumptions until experimentally calibrated. "
    "Predicted temperatures do not establish food safety."
)
