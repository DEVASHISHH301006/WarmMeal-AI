"""Request and response types for whole-shelter route planning."""

from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator

from .config import MODEL_NOTE, InsulationType
from .schemas import ApiModel, CoolingCoefficient, Location, Shelter, ThermalConditions, Vehicle

Money = Annotated[float, Field(ge=0, le=1_000_000_000)]
Priority = Literal["high", "medium", "low"]


class RoutingShelter(Shelter):
    demand_meals: int = Field(gt=0, le=1_000_000)
    service_minutes: int = Field(ge=0, le=1440)


class RoutingVehicle(Vehicle):
    available: bool = True
    capacity_meals: int = Field(gt=0, le=1_000_000)
    cost_per_km_inr: float = Field(ge=0, le=10_000)
    insulation_type: InsulationType | None = None
    cooling_coefficient_per_minute: CoolingCoefficient | None = None

    @model_validator(mode="after")
    def validate_options(self) -> Self:
        if self.insulation_type is not None and self.cooling_coefficient_per_minute is not None:
            raise ValueError("Supply either a vehicle insulation preset or a custom coefficient.")
        if round(self.cost_per_km_inr, 2) != self.cost_per_km_inr:
            raise ValueError("The kilometre rate must be expressed in whole paise.")
        return self


class OptimizeRequest(ThermalConditions):
    kitchen: Location
    shelters: list[RoutingShelter] = Field(min_length=1, max_length=30)
    vehicles: list[RoutingVehicle] = Field(min_length=1, max_length=10)
    transport_budget_inr: Money
    speed_kmh: float = Field(default=20, ge=1, le=150)
    road_distance_factor: float = Field(default=1.2, ge=1.2, le=3)
    solver_time_limit_seconds: float = Field(default=3, ge=0.01, le=15)

    @field_validator("transport_budget_inr")
    @classmethod
    def whole_paise(cls, value: float) -> float:
        if round(value, 2) != value:
            raise ValueError("The transport budget must be expressed in whole paise.")
        return value

    @model_validator(mode="after")
    def unique_ids(self) -> Self:
        ids = [item.id for item in (self.kitchen, *self.shelters, *self.vehicles)]
        if any(not key.strip() for key in ids) or len(ids) != len(set(ids)):
            raise ValueError("Kitchen, shelter and vehicle IDs must be nonblank and unique.")
        return self


class DeliveryStop(Location):
    priority: Priority
    delivered_meals: int
    service_minutes: int
    estimated_leg_km: float
    estimated_arrival_minutes: float
    predicted_temp_c: float


class VehicleRoute(ApiModel):
    vehicle_id: str
    available: bool
    capacity_meals: int
    delivered_meals: int
    utilization_pct: float
    insulation_type: InsulationType | None
    cooling_coefficient_per_minute: float
    deadline_status: Literal["finite", "already_below_target", "no_deadline"]
    max_delivery_minutes: float | None
    stops: list[DeliveryStop]
    estimated_distance_km: float
    estimated_return_minutes: float
    transport_cost_inr: float


class UnservedShelter(Shelter):
    reasons: list[str]


class DeliveryPlan(ApiModel):
    service_status: Literal["full", "partial", "none"]
    routes: list[VehicleRoute]
    delivered_meals: int
    high_priority_meals_delivered: int
    unserved_meals: int
    unserved_shelters: list[UnservedShelter]
    estimated_distance_km: float
    transport_cost_inr: float
    remaining_budget_inr: float
    minimum_arrival_temp_c: float | None
    thermal_warnings: list[str]
    budget_warnings: list[str]
    constraint_violations: list[str]


class Comparison(ApiModel):
    delivered_meals_delta: int
    high_priority_meals_delta: int
    unserved_meals_delta: int
    estimated_distance_km_delta: float
    transport_cost_inr_delta: float
    minimum_arrival_temp_c_delta: float | None
    constraint_violations_delta: int
    note: str


class Assumptions(ThermalConditions):
    speed_kmh: float
    road_distance_factor: float
    transport_budget_inr: Money
    solver_time_limit_seconds: float
    distance_note: str = "Estimated Haversine distance times a factor. No road or traffic data."
    timing_note: str = "Simultaneous departures. Earlier service counts toward each arrival."
    cost_note: str = "Travel only, including the kitchen return. Each leg rounds up to one paisa."
    delivery_note: str = "One trip per available vehicle. Whole shelters only."
    model_note: str = MODEL_NOTE


class OptimizeResponse(ApiModel):
    solver_status: str
    solver_stages: dict[str, str]
    optimality_proven: bool
    solution_source: Literal["ortools", "baseline_fallback"]
    kitchen: Location
    optimized: DeliveryPlan
    baseline: DeliveryPlan
    comparison: Comparison
    assumptions: Assumptions
