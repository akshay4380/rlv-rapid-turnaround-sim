import pytest

from vehicle import StageConfig, VehicleConfig, payload_reserve_trade, thermal_soak


def test_mass_conservation():
    first = StageConfig("first", 180000, 0.10, reserve_fraction=0.02)
    second = StageConfig("second", 80000, 0.14, reserve_fraction=0.05)
    vehicle = VehicleConfig(first, second, 15000)
    balance = vehicle.mass_balance()

    expected_wet = first.wet_mass_kg + second.wet_mass_kg + 15000
    assert balance["wet"] == pytest.approx(expected_wet)
    assert (
        balance["dry"]
        + balance["usable_propellant"]
        + balance["reserve"]
    ) == pytest.approx(expected_wet, rel=1e-6)


@pytest.mark.parametrize("reserve", [-0.1, 1.0])
def test_stage_reserve_bounds(reserve):
    with pytest.raises(ValueError):
        StageConfig("stage", 1000, 0.2, reserve_fraction=reserve)


def test_payload_reserve_monotonic_and_bounded():
    trade = payload_reserve_trade(15000, 100, (0.0, 0.02, 0.05, 0.10))
    assert trade[0][1] == 15000
    assert all(a_payload >= b_payload for (_, a_payload), (_, b_payload) in zip(trade, trade[1:]))


def test_tps_soak_bounds():
    result = thermal_soak(600, 80, 700, 550000)
    assert 0 <= result["utilization"]
    assert result["absorbed_kj_m2"] == pytest.approx(420000)
