"""Newton's law of cooling for constant ambient temperature and constant k."""

import math

from pydantic import validate_call

from ..config import DEFAULT_INSULATION, INSULATION_COEFFICIENTS
from ..schemas import (
    CoolingCoefficient,
    CurveRequest,
    CurveResponse,
    ElapsedMinutes,
    PredictionRequest,
    PredictionResponse,
    TemperatureC,
    TemperaturePoint,
    ThermalRequest,
    ThermalSummary,
)


@validate_call(config={"strict": True})
def predict_temperature(
    initial_temp_c: TemperatureC,
    ambient_temp_c: TemperatureC,
    cooling_coefficient_per_minute: CoolingCoefficient,
    elapsed_minutes: ElapsedMinutes,
) -> float:
    """Predict the temperature at arrival, including when the surroundings are warmer."""
    if elapsed_minutes == 0:
        return initial_temp_c
    decay = math.exp(-cooling_coefficient_per_minute * elapsed_minutes)
    return ambient_temp_c + (initial_temp_c - ambient_temp_c) * decay


@validate_call(config={"strict": True})
def maximum_delivery_minutes(
    initial_temp_c: TemperatureC,
    ambient_temp_c: TemperatureC,
    target_temp_c: TemperatureC,
    cooling_coefficient_per_minute: CoolingCoefficient,
) -> float | None:
    """Return the time until the minimum is crossed, or None for no crossing."""
    if initial_temp_c < target_temp_c:
        return 0.0
    if ambient_temp_c >= target_temp_c:
        # This includes approaching the target asymptotically from above.
        return None

    # Invert Newton's law. log1p preserves precision near the initial temperature.
    margin = (initial_temp_c - target_temp_c) / (target_temp_c - ambient_temp_c)
    log_ratio = math.log1p(margin)
    if math.isinf(log_ratio):
        # The ratio can overflow for a target extremely close to ambient.
        log_ratio = math.log(initial_temp_c - ambient_temp_c) - math.log(
            target_temp_c - ambient_temp_c
        )
    return log_ratio / cooling_coefficient_per_minute


def thermal_summary(request: ThermalRequest) -> ThermalSummary:
    preset = None
    k = request.cooling_coefficient_per_minute
    if k is None:
        preset = request.insulation_type or DEFAULT_INSULATION
        k = INSULATION_COEFFICIENTS[preset]

    deadline = maximum_delivery_minutes(
        request.initial_temp_c, request.ambient_temp_c, request.target_temp_c, k
    )
    warnings = []
    if request.initial_temp_c < request.target_temp_c:
        status = "already_below_target"
        warnings.append("Initial temperature is below the target.")
    elif deadline is None:
        status = "no_deadline"
    else:
        status = "finite"

    return ThermalSummary(
        initial_temp_c=request.initial_temp_c,
        ambient_temp_c=request.ambient_temp_c,
        target_temp_c=request.target_temp_c,
        insulation_type=preset,
        cooling_coefficient_per_minute=k,
        coefficient_source="illustrative_preset" if preset else "user_supplied",
        deadline_status=status,
        max_delivery_minutes=deadline,
        warnings=warnings,
    )


def temperature_point(summary: ThermalSummary, minutes: float) -> TemperaturePoint:
    temperature = predict_temperature(
        summary.initial_temp_c,
        summary.ambient_temp_c,
        summary.cooling_coefficient_per_minute,
        minutes,
    )
    # At the exact crossing, avoid a spurious warning due to floating-point rounding.
    if summary.deadline_status == "finite" and minutes == summary.max_delivery_minutes:
        temperature = summary.target_temp_c
    return TemperaturePoint(
        elapsed_minutes=minutes,
        predicted_temp_c=temperature,
        below_target=temperature < summary.target_temp_c,
    )


def predict_arrival(request: PredictionRequest) -> PredictionResponse:
    summary = thermal_summary(request)
    arrival = temperature_point(summary, request.elapsed_minutes)
    if arrival.below_target:
        summary.warnings.append("Predicted arrival temperature is below the target.")
    return PredictionResponse(**summary.model_dump(), **arrival.model_dump())


def temperature_curve(request: CurveRequest) -> CurveResponse:
    summary = thermal_summary(request)
    times = range(0, request.duration_minutes, request.step_minutes)
    points = [temperature_point(summary, minute) for minute in times]
    # Include the end exactly once, even for a partial step or a zero duration.
    points.append(temperature_point(summary, request.duration_minutes))
    if any(point.below_target for point in points):
        summary.warnings.append("One or more curve points are below the target.")
    return CurveResponse(**summary.model_dump(), points=points)
