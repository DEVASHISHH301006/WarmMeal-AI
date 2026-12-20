"""FastAPI entry point for WarmMeal AI."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import APP_VERSION, CORS_ORIGINS, MODEL_NOTE
from .routers import demo, finance, optimize, thermal, weather
from .schemas import HealthResponse, ValidationErrorResponse, ValidationIssue
from .services.weather import WeatherUnavailable
from .weather_schemas import WeatherError

app = FastAPI(
    title="WarmMeal AI",
    version=APP_VERSION,
    description=(
        "Deliver warmth. Optimise resources. Maximise impact.\n\n"
        "Thermal predictions, routing and INR planning with optional Open-Meteo data. " + MODEL_NOTE
    ),
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.exception_handler(RequestValidationError)
async def invalid_request(_: Request, exc: RequestValidationError) -> JSONResponse:
    # Keep a stable error shape and never echo raw input, including NaN or Infinity.
    result = ValidationErrorResponse(
        detail=[
            ValidationIssue(loc=list(error["loc"]), msg=error["msg"], type=error["type"])
            for error in exc.errors()
        ]
    )
    return JSONResponse(status_code=422, content=result.model_dump())


@app.exception_handler(WeatherUnavailable)
async def weather_error(_: Request, exc: WeatherUnavailable) -> JSONResponse:
    status = 502 if exc.error.code == "invalid_weather" else 503
    return JSONResponse(status_code=status, content=exc.error.model_dump())


@app.get("/health", response_model=HealthResponse, tags=["System"])
def health() -> HealthResponse:
    """Confirm that the local API is running."""
    return HealthResponse(status="ok", version=APP_VERSION)


app.include_router(demo.router, prefix="/api/v1")
for router in (thermal.router, optimize.router, finance.router, weather.router):
    app.include_router(router, prefix="/api/v1", responses={
        502: {"model": WeatherError, "description": "Invalid or expired Open-Meteo data"},
        503: {"model": WeatherError, "description": "Weather service unavailable"},
    })
