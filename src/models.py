from dataclasses import dataclass, field
from typing import Dict, Tuple

# Llojet e burimeve
RESOURCES = ["food", "water", "energy", "fuel", "medicine", "minerals", "materials"]


@dataclass(slots=True)
class Planet:
    id: int
    x: float
    y: float
    population: int
    production: Dict[str, float]
    consumption: Dict[str, float]
    stock: Dict[str, float]
    storage_capacity: float
    tech_level: int
    defense: int
    importance: float
    kind: str = "planet"  # "planet", "colony", "station"


@dataclass(slots=True)
class Route:
    source: int
    target: int
    distance: float
    travel_time: float
    fuel_cost: float
    risk: float
    capacity: float
    reliability: float
    available: bool = True
    time_factor: float = 1.0      # koha = distanca * time_factor / shpejtësia
    wormhole: bool = False
    travel_time_std: float = 0.0  # pasiguria e kohës (devijimi standard)


@dataclass(slots=True)
class Spacecraft:
    id: int
    location: int
    cargo_capacity: float
    fuel_capacity: float
    fuel: float
    speed: float
    reliability: float
    operating_cost: float
    available_at: float = 0.0
    alive: bool = True
    ship_type: str = "cargo"
    capabilities: Tuple[str, ...] = ("cargo",)


@dataclass(slots=True)
class Mission:
    id: int
    origin: int
    destination: int
    cargo_type: str
    cargo_amount: float
    deadline: float
    priority: int
    importance: float
    status: str = "pending"
    required_capability: str = "cargo"


@dataclass(slots=True)
class Facility:
    id: int
    name: str
    cost: float
    build_time: float
    value: float
    planet_id: int = 0
    resource_impact: Dict[str, float] = field(default_factory=dict)
    population_impact: float = 0.0
    energy_impact: float = 0.0
    defense_impact: int = 0
    storage_impact: float = 0.0
    tech_impact: int = 0