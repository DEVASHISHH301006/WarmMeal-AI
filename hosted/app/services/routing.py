"""Shared integer travel, cost and cooling data. Node zero is the kitchen."""

import math
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from ..routing_schemas import OptimizeRequest, RoutingVehicle
from ..schemas import Location, ThermalRequest, ThermalSummary
from .thermal import thermal_summary

Matrix = list[list[int]]
Routes = list[list[int]]  # Shelter indices per vehicle, excluding the implicit depot.


def haversine_km(a: Location, b: Location) -> float:
    """Great-circle estimate using a spherical Earth with mean radius 6371 km."""
    lat_a, lat_b = math.radians(a.latitude), math.radians(b.latitude)
    dlon = math.radians(math.remainder(b.longitude - a.longitude, 360))
    h = math.sin((lat_b - lat_a) / 2) ** 2
    h += math.cos(lat_a) * math.cos(lat_b) * math.sin(dlon / 2) ** 2
    return 12_742 * math.asin(math.sqrt(min(1.0, h)))


def travel_matrices(request: OptimizeRequest) -> tuple[Matrix, Matrix]:
    locations = [request.kitchen, *request.shelters]
    metres = [
        [math.ceil(round(haversine_km(a, b) * request.road_distance_factor * 1000, 7))
         for b in locations]
        for a in locations
    ]
    seconds_per_metre = Fraction(18, 5) / Fraction(str(request.speed_kmh))
    seconds = [[math.ceil(m * seconds_per_metre) for m in row] for row in metres]
    return metres, seconds


def paise(inr: float) -> int:
    """Input schemas require whole paise. Avoid truncating binary floats."""
    return int(Decimal(str(inr)) * 100)


@dataclass
class Truck:
    vehicle: RoutingVehicle
    thermal: ThermalSummary
    costs: Matrix  # paise per directed leg, including returns
    latest_second: int  # inclusive, -1 means packing already violated the target


@dataclass
class Problem:
    request: OptimizeRequest
    metres: Matrix
    seconds: Matrix
    service: list[int]
    meals: list[int]
    trucks: list[Truck]
    budget: int
    prepared_meals: int
    horizon: int

    @property
    def nodes(self) -> range:
        return range(1, len(self.meals))


def build_problem(request: OptimizeRequest, *, prepared_meals: int | None = None) -> Problem:
    metres, seconds = travel_matrices(request)
    service = [0, *(s.service_minutes * 60 for s in request.shelters)]
    meals = [0, *(s.demand_meals for s in request.shelters)]
    # Upper bound for any simple tour, including an unconstrained return.
    horizon = sum(service) + len(meals) * max(map(max, seconds))
    trucks = []
    for vehicle in request.vehicles:
        thermal = thermal_summary(ThermalRequest(
            initial_temp_c=request.initial_temp_c,
            ambient_temp_c=request.ambient_temp_c,
            target_temp_c=request.target_temp_c,
            insulation_type=vehicle.insulation_type,
            cooling_coefficient_per_minute=vehicle.cooling_coefficient_per_minute,
        ))
        latest = horizon
        if thermal.deadline_status == "already_below_target":
            latest = -1
        elif thermal.max_delivery_minutes is not None:
            latest = min(horizon, math.floor(thermal.max_delivery_minutes * 60))
        rate = paise(vehicle.cost_per_km_inr)
        costs = [[(m * rate + 999) // 1000 for m in row] for row in metres]
        trucks.append(Truck(vehicle, thermal, costs, latest))
    stock = sum(meals) if prepared_meals is None else prepared_meals
    return Problem(request, metres, seconds, service, meals, trucks,
                   paise(request.transport_budget_inr), stock, horizon)
