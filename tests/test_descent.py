import numpy as np
import pytest

from descent import DescentConfig, abort_downrange_trade, monte_carlo_landing, simulate_descent


def test_descent_outputs_and_bounds():
    result = simulate_descent(DescentConfig(), seed=123)
    assert result["landed"] is False or result["altitude_m"][-1] <= 0
    assert np.isfinite(result["downrange_m"]).all()
    assert np.all(result["dynamic_pressure_pa"] >= 0)
    assert np.all(result["heating_mw_m2"] >= 0)


def test_descent_is_deterministic():
    cfg = DescentConfig()
    one = simulate_descent(cfg, seed=42)
    two = simulate_descent(cfg, seed=42)
    assert np.array_equal(one["downrange_m"], two["downrange_m"])
    assert one["downrange_error_m"] == two["downrange_error_m"]


def test_downrange_abort_trade_is_bounded():
    trade = abort_downrange_trade(
        DescentConfig(),
        (0.0, 2500.0, 5000.0),
        seed=3,
    )
    assert len(trade) == 3
    assert all(target >= 0 and error >= 0 for target, error, _ in trade)


def test_monte_carlo_covariance_shape():
    dispersion = monte_carlo_landing(DescentConfig(), runs=12, seed=5)
    assert dispersion["points_m"].shape == (12, 2)
    assert dispersion["covariance"].shape == (2, 2)
    assert dispersion["ellipse_axes_m"].shape == (2,)


def test_ar1_gust_model_is_deterministic():
    cfg = DescentConfig(gust_model="ar1", gust_tau_s=4.0)
    one = simulate_descent(cfg, seed=42)
    two = simulate_descent(cfg, seed=42)
    assert np.array_equal(one["wind_m_s"], two["wind_m_s"])


def test_gust_model_validation():
    with pytest.raises(ValueError, match="gust_model"):
        DescentConfig(gust_model="invalid")
    with pytest.raises(ValueError, match="gust_tau_s"):
        DescentConfig(gust_tau_s=0)
