import numpy as np

from src.descent import DescentConfig, simulate_descent, simulate_six_dof
from src.vehicle import StageConfig, VehicleConfig, thermal_soak


def test_vehicle_mass_is_conservative():
    first = StageConfig("first", 180000, 0.10, 0.05, 8, 80, reserve_fraction=0.02)
    second = StageConfig("second", 80000, 0.14, 0.05)
    vehicle = VehicleConfig(first, second, 15000)
    assert vehicle.total_wet_mass_kg == 275000
    assert np.isfinite(vehicle.total_dry_mass_kg)


def test_thermal_soak_is_finite():
    result = thermal_soak(600, 80, 700, 550000)
    assert result["absorbed_kj_m2"] == 420000
    assert result["replace_area_m2"] >= 0


def test_descent_and_six_dof_seed_determinism():
    cfg = DescentConfig()
    a = simulate_descent(cfg, seed=42)
    b = simulate_descent(cfg, seed=42)
    six = simulate_six_dof(seed=42)
    assert np.array_equal(a["altitude_m"], b["altitude_m"])
    assert len(six["pitch_rad"]) == len(six["altitude_m"])
