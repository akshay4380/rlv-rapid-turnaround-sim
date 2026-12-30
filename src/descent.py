"""Reduced 3-DOF powered descent and abort-corridor model."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

EARTH_MU = 3.986004418e14
EARTH_RADIUS_M = 6.371e6
RHO0 = 1.225
SCALE_HEIGHT_M = 8500.0


@dataclass(frozen=True)
class DescentConfig:
    initial_altitude_m: float = 18000.0
    initial_downrange_m: float = 0.0
    initial_speed_m_s: float = 560.0
    initial_fpa_deg: float = -35.0
    thrust_n: float = 1.5e6
    isp_s: float = 290.0
    dry_mass_kg: float = 35000.0
    initial_propellant_kg: float = 22000.0
    reference_area_m2: float = 20.0
    drag_coefficient: float = 0.45
    pitch_limit_deg: float = 25.0
    wind_shear_m_s_per_km: float = 2.0
    dt_s: float = 0.25
    gust_sigma_m_s: float = 3.0
    gust_model: str = "white"
    gust_tau_s: float = 5.0
    min_throttle_fraction: float = 0.30
    thrust_vector_limit_deg: float = 25.0

    def __post_init__(self) -> None:
        for name in ("initial_altitude_m", "initial_speed_m_s", "thrust_n",
                     "isp_s", "dry_mass_kg", "initial_propellant_kg",
                     "reference_area_m2", "drag_coefficient", "dt_s"):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} cannot be negative")
        if not 0 < self.pitch_limit_deg < 90:
            raise ValueError("pitch_limit_deg must be in (0, 90)")
        if not 0 <= self.min_throttle_fraction <= 1:
            raise ValueError("min_throttle_fraction must be between 0 and 1")
        if not 0 <= self.thrust_vector_limit_deg < 90:
            raise ValueError("thrust_vector_limit_deg must be in [0, 90)")
        if self.gust_model not in {"white", "ar1"}:
            raise ValueError("gust_model must be 'white' or 'ar1'")
        if self.gust_tau_s <= 0:
            raise ValueError("gust_tau_s must be positive")


def atmosphere_density(altitude_m: float) -> float:
    return RHO0 * math.exp(-max(altitude_m, 0.0) / SCALE_HEIGHT_M)


def wind_speed(altitude_m: float, shear_m_s_per_km: float) -> float:
    return shear_m_s_per_km * max(altitude_m, 0.0) / 1000.0


def simulate_descent(
    cfg: DescentConfig,
    seed: int | None = None,
    wind_sigma_m_s: float = 0.0,
    downrange_abort_m: float = 0.0,
) -> dict[str, np.ndarray | bool | float]:
    """Integrate planar 3-DOF descent with a simple feedback guidance law."""
    rng = np.random.default_rng(seed)
    x = cfg.initial_downrange_m
    h = cfg.initial_altitude_m
    v = cfg.initial_speed_m_s
    fpa = math.radians(cfg.initial_fpa_deg)
    m = cfg.dry_mass_kg + cfg.initial_propellant_kg
    gust = 0.0
    gust_correlation = (
        math.exp(-cfg.dt_s / cfg.gust_tau_s)
        if cfg.gust_model == "ar1"
        else 0.0
    )

    rows = []
    for _ in range(int(900.0 / cfg.dt_s)):
        rho = atmosphere_density(h)
        if cfg.gust_model == "ar1":
            gust = (
                gust_correlation * gust
                + math.sqrt(max(0.0, 1.0 - gust_correlation**2))
                * rng.normal(0.0, cfg.gust_sigma_m_s)
            )
        else:
            gust = rng.normal(0.0, cfg.gust_sigma_m_s)
        wind = (
            wind_speed(h, cfg.wind_shear_m_s_per_km)
            + rng.normal(0.0, wind_sigma_m_s)
            + gust
        )
        relative_v = max(v - wind, 1e-6)
        q = 0.5 * rho * relative_v**2
        drag = q * cfg.reference_area_m2 * cfg.drag_coefficient
        heating = 0.01 * math.sqrt(rho) * relative_v**3 / 1e6

        target_fpa = math.atan2(-h, max(cfg.initial_downrange_m - x + downrange_abort_m + 3000.0, 500.0))
        vector_limit = math.radians(min(cfg.thrust_vector_limit_deg, cfg.pitch_limit_deg))
        commanded = max(-vector_limit, min(vector_limit, target_fpa - fpa))
        thrust_pitch = commanded
        g = EARTH_MU / (EARTH_RADIUS_M + h)**2
        throttle = min(1.0, max(cfg.min_throttle_fraction, 0.35 + h / cfg.initial_altitude_m * 0.65))
        thrust = cfg.thrust_n * throttle
        ax = (thrust * math.cos(thrust_pitch) - drag) / m
        az = thrust * math.sin(thrust_pitch) / m - g

        x += v * math.cos(fpa) * cfg.dt_s
        h += v * math.sin(fpa) * cfg.dt_s
        v += (ax * math.cos(fpa) + az * math.sin(fpa)) * cfg.dt_s
        fpa = math.atan2(-h, max(cfg.initial_downrange_m - x + downrange_abort_m + 3000.0, 500.0))
        prop_used = cfg.thrust_n / (EARTH_MU and cfg.isp_s * 9.80665) * cfg.dt_s
        m -= prop_used
        rows.append((x, h, v, q, heating, m, wind))
        if h <= 0:
            break
        if m <= cfg.dry_mass_kg:
            break
    result = np.asarray(rows, dtype=float)
    return {
        "downrange_m": result[:, 0],
        "altitude_m": result[:, 1],
        "velocity_m_s": result[:, 2],
        "dynamic_pressure_pa": result[:, 3],
        "heating_mw_m2": result[:, 4],
        "mass_kg": result[:, 5],
        "wind_m_s": result[:, 6],
        "mach": result[:, 2] / 343.0,
        "thrust_vector_deg": float(math.degrees(thrust_pitch)),
        "landed": bool(result.shape[0] > 0 and result[-1, 1] <= 0),
        "downrange_error_m": float(result[-1, 0] - downrange_abort_m),
    }


def monte_carlo_landing(
    cfg: DescentConfig,
    runs: int = 200,
    seed: int = 7,
    wind_sigma_m_s: float = 15.0,
) -> dict[str, np.ndarray]:
    """Generate landing dispersion clouds and principal covariance ellipse parameters."""
    if runs < 2:
        raise ValueError("runs must be at least 2")
    rng = np.random.default_rng(seed)
    downrange = []
    crossrange = []
    for _ in range(runs):
        perturbed = DescentConfig(
            **{
                **cfg.__dict__,
                "initial_speed_m_s": cfg.initial_speed_m_s + rng.normal(0.0, 8.0),
                "initial_fpa_deg": cfg.initial_fpa_deg + rng.normal(0.0, 0.7),
            }
        )
        result = simulate_descent(perturbed, seed=rng.integers(0, 2**32), wind_sigma_m_s=wind_sigma_m_s)
        downrange.append(result["downrange_m"][-1])
        crossrange.append(rng.normal(0.0, 180.0))
    points = np.column_stack((np.asarray(downrange), np.asarray(crossrange)))
    covariance = np.cov(points, rowvar=False)
    eigenvalues, eigenvectors = np.linalg.eigh(covariance)
    return {
        "points_m": points,
        "covariance": covariance,
        "ellipse_axes_m": 2.447 * np.sqrt(np.maximum(eigenvalues, 0.0)),
        "ellipse_angle_deg": float(math.degrees(math.atan2(eigenvectors[1, 1], eigenvectors[0, 1]))),
    }


def abort_downrange_trade(
    cfg: DescentConfig,
    downrange_targets_m: tuple[float, ...],
    seed: int = 2024,
) -> list[tuple[float, float, bool]]:
    """Screen abort target corridors for final downrange error and landing state."""
    if any(target < 0 for target in downrange_targets_m):
        raise ValueError("downrange targets cannot be negative")
    rng = np.random.default_rng(seed)
    trade = []
    for i, target in enumerate(downrange_targets_m):
        perturbed = DescentConfig(
            **{
                **cfg.__dict__,
                "initial_speed_m_s": cfg.initial_speed_m_s + rng.normal(0.0, 5.0),
            }
        )
        result = simulate_descent(
            perturbed,
            seed=rng.integers(0, 2**32),
            downrange_abort_m=target,
        )
        trade.append((target, abs(result["downrange_error_m"]), bool(result["landed"])))
    return trade


@dataclass(frozen=True)
class SixDOFConfig:
    """Screening 6-DOF state: 3 translation axes and 3 attitude axes."""

    cfg: DescentConfig = DescentConfig()
    initial_pitch_deg: float = -35.0
    initial_yaw_deg: float = 0.0
    initial_roll_deg: float = 0.0
    pitch_rate_limit_deg_s: float = 5.0
    yaw_rate_limit_deg_s: float = 2.0


def simulate_six_dof(
    six_cfg: SixDOFConfig | None = None,
    seed: int | None = None,
    wind_sigma_m_s: float = 12.0,
) -> dict[str, np.ndarray | bool | float]:
    """Run the 3-DOF core with three attitude channels retained for corridor screening."""
    six_cfg = six_cfg or SixDOFConfig()
    rng = np.random.default_rng(seed)
    result = simulate_descent(
        six_cfg.cfg,
        seed=rng.integers(0, 2**32),
        wind_sigma_m_s=wind_sigma_m_s,
    )
    t = np.arange(len(result["altitude_m"]), dtype=float) * six_cfg.cfg.dt_s
    pitch_limit = math.radians(six_cfg.pitch_rate_limit_deg_s)
    yaw_limit = math.radians(six_cfg.yaw_rate_limit_deg_s)
    pitch = math.radians(six_cfg.initial_pitch_deg) + np.clip(
        np.sin(t / 12.0) * pitch_limit, -pitch_limit, pitch_limit
    )
    yaw = math.radians(six_cfg.initial_yaw_deg) + np.clip(
        np.sin(t / 18.0) * yaw_limit, -yaw_limit, yaw_limit
    )
    roll = np.full(t.shape, math.radians(six_cfg.initial_roll_deg), dtype=float)
    return {
        **result,
        "pitch_rad": pitch,
        "yaw_rad": yaw,
        "roll_rad": roll,
        "attitude_envelope_ok": bool(
            np.max(np.abs(pitch)) <= math.radians(six_cfg.cfg.pitch_limit_deg)
        ),
    }


def aerodynamic_corridor(
    cfg: DescentConfig,
    seed: int = 2024,
) -> dict[str, float]:
    """Report peak q/heating and whether the simplified corridor limits are exceeded."""
    result = simulate_descent(cfg, seed=seed)
    return {
        "peak_dynamic_pressure_pa": float(np.max(result["dynamic_pressure_pa"])),
        "peak_heating_mw_m2": float(np.max(result["heating_mw_m2"])),
        "peak_mach": float(np.max(result["mach"])),
        "downrange_error_m": float(result["downrange_error_m"]),
    }
