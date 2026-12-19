"""FastAPI entry point for WarmMeal AI."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import APP_VERSION, CORS_ORIGINS, MODEL_NOTE
from .routers import demo, finance, optimize, thermal
from .schemas import HealthResponse, ValidationErrorResponse, ValidationIssue

app = FastAPI(
    title="WarmMeal AI",
    version=APP_VERSION,
    description=(
        "Deliver warmth. Optimise resources. Maximise impact.\n\n"
        "Synthetic demo data, thermal predictions, vehicle routing and INR budget analysis. " + MODEL_NOTE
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


@app.get("/health", response_model=HealthResponse, tags=["System"])
def health() -> HealthResponse:
    """Confirm that the local API is running."""
    return HealthResponse(status="ok", version=APP_VERSION)


app.include_router(demo.router, prefix="/api/v1")
app.include_router(thermal.router, prefix="/api/v1")
app.include_router(optimize.router, prefix="/api/v1")
app.include_router(finance.router, prefix="/api/v1")
