import pytest

from economics import EconomicConfig, cost_per_kg, cost_sensitivity


def test_cost_sensitivity_is_positive():
    cfg = EconomicConfig()
    costs = cost_sensitivity(cfg, (12, 24, 48), (0.02, 0.08, 0.15))
    assert len(costs) == 9
    assert all(value > 0 for value in costs.values())


def test_cost_sensitivity_bounds():
    cfg = EconomicConfig()
    with pytest.raises(ValueError):
        cost_per_kg(cfg, 24, 1.2)
    with pytest.raises(ValueError):
        cost_per_kg(cfg, 0)
