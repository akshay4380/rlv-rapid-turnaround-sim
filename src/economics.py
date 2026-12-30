"""Cost-per-kg sensitivity model."""

from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class EconomicConfig:
    vehicle_development_cost_musd: float = 500.0
    vehicle_recurrable_cost_musd: float = 35.0
    refurbishment_cost_musd: float = 0.8
    pad_operations_cost_musd_per_flight: float = 0.25
    launch_vehicles: int = 3
    design_lifetime_flights: int = 100
    payload_kg: float = 15000.0
    annual_flights: int = 24
    inspection_failure_probability: float = 0.08
    failure_extra_cost_musd: float = 0.7

    def __post_init__(self) -> None:
        if self.launch_vehicles < 1:
            raise ValueError("launch_vehicles must be at least 1")
        if self.design_lifetime_flights < 1:
            raise ValueError("design_lifetime_flights must be at least 1")
        if self.payload_kg <= 0:
            raise ValueError("payload_kg must be positive")
        if not 0 <= self.inspection_failure_probability <= 1:
            raise ValueError("inspection failure probability must be in [0, 1]")


def cost_per_kg(
    cfg: EconomicConfig,
    cadence_flights_per_year: int,
    inspection_failure_probability: float | None = None,
) -> float:
    if cadence_flights_per_year < 1:
        raise ValueError("cadence_flights_per_year must be at least 1")
    failure = (
        cfg.inspection_failure_probability
        if inspection_failure_probability is None
        else inspection_failure_probability
    )
    if not 0 <= failure <= 1:
        raise ValueError("inspection failure probability must be in [0, 1]")

    total_flights = cfg.launch_vehicles * cfg.design_lifetime_flights
    development_per_fleet = cfg.vehicle_development_cost_musd / total_flights
    prop_and_ops = (
        cfg.vehicle_recurrable_cost_musd
        + cfg.refurbishment_cost_musd
        + cfg.pad_operations_cost_musd_per_flight
        + cfg.failure_extra_cost_musd * failure
    )
    realized_payload = cfg.payload_kg * (1 - 0.002 * cadence_flights_per_year)
    realized_payload = max(cfg.payload_kg * 0.25, realized_payload)
    return (development_per_fleet + prop_and_ops) * 1e6 / realized_payload


def cost_sensitivity(
    cfg: EconomicConfig,
    cadences: tuple[int, ...],
    failures: tuple[float, ...],
) -> dict[tuple[int, float], float]:
    if any(c < 1 for c in cadences):
        raise ValueError("cadences must be positive")
    if any(f < 0 or f > 1 for f in failures):
        raise ValueError("failure rates must be in [0, 1]")
    return {
        (cadence, failure): cost_per_kg(cfg, cadence, failure)
        for cadence in cadences
        for failure in failures
    }


def reserve_propellant_sensitivity(
    cfg: EconomicConfig,
    reserve_fractions: tuple[float, ...],
    cadence_flights_per_year: int,
    reserve_cost_usd_per_kg: float = 1.25,
) -> list[tuple[float, float, float]]:
    """Estimate payload, reserve propellant, and cost-per-kg reserve tradeoff."""
    if cadence_flights_per_year < 1:
        raise ValueError("cadence_flights_per_year must be at least 1")
    if reserve_cost_usd_per_kg < 0:
        raise ValueError("reserve_cost_usd_per_kg cannot be negative")
    output: list[tuple[float, float, float]] = []
    for reserve in reserve_fractions:
        if not 0 <= reserve <= 1:
            raise ValueError("reserve fractions must be in [0, 1]")
        reserve_kg = cfg.payload_kg * reserve
        available_payload = max(0.0, cfg.payload_kg - reserve_kg)
        reserve_cfg = EconomicConfig(
            **{
                **cfg.__dict__,
                "payload_kg": available_payload if available_payload > 0 else cfg.payload_kg,
            }
        )
        cost = cost_per_kg(reserve_cfg, cadence_flights_per_year)
        cost += reserve_kg * reserve_cost_usd_per_kg / max(available_payload, 1.0)
        output.append((reserve, reserve_kg, cost))
    return output
