"""Deterministic checks that do not need a network, server or cloud account."""

import math

import pytest
from pydantic import ValidationError

from app.schemas import CurveRequest, PredictionRequest
from app.services.thermal import (
    maximum_delivery_minutes,
    predict_arrival,
    predict_temperature,
    temperature_curve,
)

CONDITIONS = {"initial_temp_c": 80, "ambient_temp_c": 5, "target_temp_c": 60}


def test_one_half_life_halves_the_difference_from_ambient():
    k = math.log(2) / 30
    assert predict_temperature(80, 5, k, 0) == 80
    assert predict_temperature(80, 5, k, 30) == pytest.approx(42.5)
    assert predict_temperature(80, 5, k, 60) == pytest.approx(23.75)


def test_constant_temperature_and_long_time_limit():
    assert predict_temperature(15, 15, 0.01, 100) == 15
    assert predict_temperature(80, -10, 0.01, 1_000_000) == -10


@pytest.mark.parametrize("k", [0, -0.01, 1e-12, math.inf, math.nan, True])
def test_invalid_coefficient_is_rejected_by_both_calculations(k):
    with pytest.raises(ValidationError):
        predict_temperature(80, 5, k, 20)
    with pytest.raises(ValidationError):
        maximum_delivery_minutes(80, 5, 60, k)


def test_negative_time_is_rejected():
    with pytest.raises(ValidationError):
        predict_temperature(80, 5, 0.01, -1)


def test_deadline_inverts_the_prediction_and_does_not_mark_equality_below():
    deadline = maximum_delivery_minutes(80, 5, 60, 0.007)
    assert deadline == pytest.approx(math.log(75 / 55) / 0.007)
    assert predict_temperature(80, 5, 0.007, deadline) == pytest.approx(60)

    at_target = predict_arrival(PredictionRequest(**CONDITIONS, elapsed_minutes=deadline))
    assert at_target.deadline_status == "finite"
    assert at_target.predicted_temp_c == 60
    assert not at_target.below_target
    assert at_target.warnings == []

    late = predict_arrival(PredictionRequest(**CONDITIONS, elapsed_minutes=deadline + 0.1))
    assert late.below_target
    assert late.warnings


@pytest.mark.parametrize("ambient", [60, 65, 80, 95])
def test_no_finite_deadline_when_ambient_is_at_least_target(ambient):
    result = predict_arrival(
        PredictionRequest(
            initial_temp_c=80, ambient_temp_c=ambient, target_temp_c=60, elapsed_minutes=30
        )
    )
    assert result.deadline_status == "no_deadline"
    assert result.max_delivery_minutes is None
    assert not result.below_target
    assert not result.warnings


def test_starting_at_target_in_cold_air_leaves_zero_minutes():
    assert maximum_delivery_minutes(60, 5, 60, 0.01) == 0
    assert maximum_delivery_minutes(60, 60, 60, 0.01) is None


@pytest.mark.parametrize("ambient", [5, 90])
def test_initial_violation_stays_reported_even_if_food_warms_up(ambient):
    result = predict_arrival(
        PredictionRequest(
            initial_temp_c=50, ambient_temp_c=ambient, target_temp_c=60, elapsed_minutes=90
        )
    )
    assert result.deadline_status == "already_below_target"
    assert result.max_delivery_minutes == 0
    assert result.warnings[0] == "Initial temperature is below the target."
    assert result.below_target == (ambient == 5)


def test_presets_change_the_deadline_and_temperature():
    arrivals = [
        predict_arrival(PredictionRequest(**CONDITIONS, elapsed_minutes=30, insulation_type=name))
        for name in ("basic_box", "insulated_box", "thermal_carrier")
    ]
    basic, insulated, carrier = arrivals
    assert basic.predicted_temp_c < insulated.predicted_temp_c < carrier.predicted_temp_c
    assert basic.max_delivery_minutes < insulated.max_delivery_minutes < carrier.max_delivery_minutes
    assert all(item.coefficient_source == "illustrative_preset" for item in arrivals)


@pytest.mark.parametrize(
    ("duration", "step", "times"),
    [(0, 5, [0]), (3, 5, [0, 3]), (10, 5, [0, 5, 10]), (12, 5, [0, 5, 10, 12])],
)
def test_curve_includes_both_endpoints_once(duration, step, times):
    curve = temperature_curve(
        CurveRequest(**CONDITIONS, duration_minutes=duration, step_minutes=step)
    )
    assert [point.elapsed_minutes for point in curve.points] == times
    temperatures = [point.predicted_temp_c for point in curve.points]
    assert temperatures == sorted(temperatures, reverse=True)
    assert curve.points[0].predicted_temp_c == 80
    assert not curve.warnings
