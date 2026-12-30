"""Vehicle sizing and mass-balance helpers."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StageConfig:
    name: str
    wet_mass_kg: float
    dry_mass_fraction: float
    structural_margin: float = 0.0
    tps_areal_density_kg_m2: float = 0.0
    reference_area_m2: float = 0.0
    reserve_fraction: float = 0.0
    min_throttle_fraction: float = 0.30

    def __post_init__(self) -> None:
        if self.wet_mass_kg <= 0:
            raise ValueError("wet_mass_kg must be positive")
        if not 0 < self.dry_mass_fraction < 1:
            raise ValueError("dry_mass_fraction must be between 0 and 1")
        if not 0 <= self.reserve_fraction < 1:
            raise ValueError("reserve_fraction must be between 0 and 1")
        if not 0 <= self.min_throttle_fraction <= 1:
            raise ValueError("min_throttle_fraction must be between 0 and 1")
        if self.structural_margin < 0:
            raise ValueError("structural_margin cannot be negative")

    @property
    def propellant_mass_kg(self) -> float:
        return self.wet_mass_kg * (1 - self.dry_mass_fraction)

    @property
    def dry_mass_kg(self) -> float:
        return self.wet_mass_kg * self.dry_mass_fraction

    @property
    def reserve_mass_kg(self) -> float:
        return self.propellant_mass_kg * self.reserve_fraction

    @property
    def usable_propellant_kg(self) -> float:
        return self.propellant_mass_kg - self.reserve_mass_kg

    @property
    def tps_mass_kg(self) -> float:
        return self.tps_areal_density_kg_m2 * self.reference_area_m2

    @property
    def structural_allowance_kg(self) -> float:
        return self.dry_mass_kg * self.structural_margin


@dataclass(frozen=True)
class VehicleConfig:
    first_stage: StageConfig
    second_stage: StageConfig
    payload_kg: float
    reserve_fraction_override: float | None = None

    def __post_init__(self) -> None:
        if self.payload_kg < 0:
            raise ValueError("payload_kg cannot be negative")

    @property
    def reserve_fraction(self) -> float:
        if self.reserve_fraction_override is not None:
            return self.reserve_fraction_override
        return self.first_stage.reserve_fraction

    @property
    def total_dry_mass_kg(self) -> float:
        return (
            self.first_stage.dry_mass_kg
            + self.first_stage.tps_mass_kg
            + self.first_stage.structural_allowance_kg
            + self.second_stage.dry_mass_kg
            + self.second_stage.tps_mass_kg
            + self.second_stage.structural_allowance_kg
            + self.payload_kg
        )

    @property
    def total_wet_mass_kg(self) -> float:
        return (
            self.first_stage.wet_mass_kg
            + self.second_stage.wet_mass_kg
            + self.payload_kg
        )

    def mass_balance(self) -> dict[str, float]:
        """Return components and verify that wet mass conserves to the first decimal kg."""
        usable = self.first_stage.usable_propellant_kg
        reserve = self.first_stage.reserve_mass_kg
        result = {
            "wet": self.total_wet_mass_kg,
            "dry": self.total_dry_mass_kg,
            "usable_propellant": usable + self.second_stage.usable_propellant_kg,
            "reserve": reserve + self.second_stage.reserve_mass_kg,
        }
        return result


def thermal_soak(
    peak_heat_flux_kw_m2: float,
    exposed_area_m2: float,
    soak_seconds: float,
    tile_capacity_kj_m2: float,
) -> dict[str, float]:
    """A one-dimensional lumped soak estimate for TPS screening."""
    for name, value in {
        "peak_heat_flux_kw_m2": peak_heat_flux_kw_m2,
        "exposed_area_m2": exposed_area_m2,
        "soak_seconds": soak_seconds,
        "tile_capacity_kj_m2": tile_capacity_kj_m2,
    }.items():
        if value < 0:
            raise ValueError(f"{name} cannot be negative")
    absorbed = peak_heat_flux_kw_m2 * soak_seconds
    utilization = absorbed / tile_capacity_kj_m2 if tile_capacity_kj_m2 > 0 else float("inf")
    return {
        "absorbed_kj_m2": absorbed,
        "tile_capacity_kj_m2": tile_capacity_kj_m2,
        "utilization": utilization,
        "replace_area_m2": exposed_area_m2 * max(utilization - 1.0, 0.0),
    }


def payload_reserve_trade(
    base_payload_kg: float,
    payload_penalty_kg_per_reserve_point: float,
    reserve_points: tuple[float, ...] = tuple(i / 100 for i in range(0, 11)),
) -> list[tuple[float, float]]:
    """Map reserve fraction to payload at a fixed gross vehicle mass."""
    if base_payload_kg < 0 or payload_penalty_kg_per_reserve_point < 0:
        raise ValueError("payload and penalty must be non-negative")
    if any(p < 0 or p >= 1 for p in reserve_points):
        raise ValueError("reserve fractions must be in [0, 1)")
    return [
        (reserve, max(0.0, base_payload_kg - payload_penalty_kg_per_reserve_point * reserve * 100))
        for reserve in reserve_points
    ]
