"""Phase 1 API types. Temperatures are Celsius and times are minutes."""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .config import MODEL_NOTE, InsulationType

TemperatureC = Annotated[float, Field(ge=-273.15, allow_inf_nan=False)]
# A small numerical floor keeps the computed time finite even for tiny k.
CoolingCoefficient = Annotated[float, Field(ge=1e-9, allow_inf_nan=False)]
ElapsedMinutes = Annotated[float, Field(ge=0, allow_inf_nan=False)]


class ApiModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class HealthResponse(ApiModel):
    status: Literal["ok"]
    version: str


class ValidationIssue(ApiModel):
    loc: list[str | int]
    msg: str
    type: str


class ValidationErrorResponse(ApiModel):
    detail: list[ValidationIssue]


class ThermalConditions(ApiModel):
    initial_temp_c: TemperatureC
    ambient_temp_c: TemperatureC
    target_temp_c: TemperatureC = Field(description="Minimum planning target in Celsius.")


class ThermalRequest(ThermalConditions):
    insulation_type: InsulationType | None = Field(
        default=None, description="Illustrative preset. Defaults to insulated_box if k is omitted."
    )
    cooling_coefficient_per_minute: CoolingCoefficient | None = Field(
        default=None, description="Custom k in inverse minutes. Omit insulation_type when set."
    )

    @model_validator(mode="after")
    def check_coefficient_choice(self) -> Self:
        if self.insulation_type is not None and self.cooling_coefficient_per_minute is not None:
            raise ValueError("Supply either insulation_type or cooling_coefficient_per_minute.")
        return self


class PredictionRequest(ThermalRequest):
    elapsed_minutes: ElapsedMinutes = Field(description="Time since packing until arrival.")


class CurveRequest(ThermalRequest):
    duration_minutes: int = Field(ge=0, le=1440, description="Whole minutes, up to one day.")
    step_minutes: int = Field(default=5, gt=0, description="Whole minutes between samples.")


class TemperaturePoint(ApiModel):
    elapsed_minutes: ElapsedMinutes
    predicted_temp_c: TemperatureC
    below_target: bool


class ThermalSummary(ThermalConditions):
    insulation_type: InsulationType | None
    cooling_coefficient_per_minute: CoolingCoefficient
    coefficient_source: Literal["illustrative_preset", "user_supplied"]
    deadline_status: Literal["finite", "already_below_target", "no_deadline"]
    max_delivery_minutes: ElapsedMinutes | None = Field(
        description="Time to the minimum target. Null if the model never drops below it."
    )
    warnings: list[str]
    model_note: str = MODEL_NOTE


class PredictionResponse(ThermalSummary, TemperaturePoint):
    pass


class CurveResponse(ThermalSummary):
    points: list[TemperaturePoint]


class Location(ApiModel):
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class Shelter(Location):
    demand_meals: int = Field(gt=0)
    priority: Literal["high", "medium", "low"]
    service_minutes: int = Field(ge=0)


class Vehicle(ApiModel):
    id: str = Field(min_length=1)
    capacity_meals: int = Field(gt=0)
    cost_per_km_inr: float = Field(ge=0)
    insulation_type: InsulationType


class DemoResponse(ThermalConditions):
    synthetic: Literal[True]
    description: str
    kitchen: Location
    shelters: list[Shelter] = Field(min_length=1)
    vehicles: list[Vehicle] = Field(min_length=1)
    transport_budget_inr: float = Field(ge=0)
    insulation_coefficients_per_minute: dict[InsulationType, CoolingCoefficient]
    model_note: str = MODEL_NOTE
