"""Publication-style visual generation."""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import json


def save_flight_envelope(result: dict, output: Path) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(11, 8), constrained_layout=True)
    t = np.arange(len(result["altitude_m"]))
    series = [
        ("Altitude", result["altitude_m"] / 1000, "km"),
        ("Mach", result.get("mach", result["velocity_m_s"] / 343.0), "Mach"),
        ("Dynamic pressure", result["dynamic_pressure_pa"] / 1000, "kPa"),
        ("Heating rate", result["heating_mw_m2"], "MW/m2"),
    ]
    for ax, (title, values, unit) in zip(axes.ravel(), series):
        ax.plot(t * 0.25, values, color="#1769aa", lw=1.8)
        ax.set_title(title)
        ax.set_xlabel("Time (s)")
        ax.set_ylabel(unit)
        ax.grid(alpha=0.25)
    fig.suptitle("Reusable First-Stage 3-DOF Descent Envelope")
    fig.savefig(output, dpi=180)
    plt.close(fig)


def save_turnaround_gantt(events, metrics: dict, output: Path) -> None:
    fig, ax = plt.subplots(figsize=(12, 6))
    colors = {
        "safing": "#5e81ac",
        "inspection": "#bf616a",
        "tile": "#d08770",
        "propellant": "#a3be8c",
        "pad": "#b48ead",
    }
    for event in events:
        ax.barh(
            event.vehicle,
            event.end_hr - event.start_hr,
            left=event.start_hr,
            color=colors[event.task],
            edgecolor="white",
            lw=0.2,
        )
    ax.set_xlabel("Elapsed time (hr)")
    ax.set_ylabel("Flight / vehicle cycle")
    ax.set_title("Turnaround Gantt by Vehicle Cycle")
    ax.grid(axis="x", alpha=0.25)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in colors.values()]
    ax.legend(handles, colors.keys(), ncols=5, loc="upper right")
    fig.savefig(output, dpi=180, bbox_inches="tight")
    plt.close(fig)


def save_dispersion(dispersion: dict, output: Path) -> None:
    fig, ax = plt.subplots(figsize=(7, 7))
    points = dispersion["points_m"] / 1000.0
    ax.scatter(points[:, 0], points[:, 1], s=12, alpha=0.55, color="#2f4b7c")
    center = np.mean(points, axis=0)
    t = np.linspace(0, 2 * np.pi, 200)
    cov = dispersion["covariance"] / 1e6
    eigenvalues, eigenvectors = np.linalg.eigh(cov)
    ellipse = (
        eigenvectors @ np.diag(2.447 * np.sqrt(np.maximum(eigenvalues, 0)))
        @ np.array([np.cos(t), np.sin(t)])
    )
    ax.plot(center[0] + ellipse[0], center[1] + ellipse[1], color="#d45087", lw=2)
    ax.axhline(0, color="0.7", lw=0.8)
    ax.axvline(0, color="0.7", lw=0.8)
    ax.set_xlabel("Downrange dispersion (km)")
    ax.set_ylabel("Crossrange dispersion (km)")
    ax.set_aspect("equal", adjustable="box")
    ax.set_title("Monte Carlo Landing/Catch Dispersion")
    ax.grid(alpha=0.25)
    fig.savefig(output, dpi=180, bbox_inches="tight")
    plt.close(fig)


def save_cost_sensitivity(
    costs: dict[tuple[int, float], float],
    output: Path,
) -> None:
    fig, ax = plt.subplots(figsize=(9, 6))
    cadences = sorted({key[0] for key in costs})
    failures = sorted({key[1] for key in costs})
    for failure in failures:
        ys = [costs[(cadence, failure)] for cadence in cadences]
        ax.plot(cadences, ys, marker="o", lw=1.8, label=f"{failure:.0%} inspection failure")
    ax.set_xlabel("Flight cadence (flights/year)")
    ax.set_ylabel("Cost per kg to LEO (USD/kg)")
    ax.set_title("Cost Sensitivity")
    ax.grid(alpha=0.25)
    ax.legend()
    fig.savefig(output, dpi=180, bbox_inches="tight")
    plt.close(fig)


def export_demo_data(
    output: Path,
    *,
    seed: int,
    wind_shear: float,
    cadence: int,
    reserve_fuel: float,
    descent: dict,
    dispersion: dict,
    turnaround_metrics: dict,
    costs: dict[tuple[int, float], float],
    reserve_trade: list[tuple[float, float]],
    abort_trade: list[tuple[float, float, bool]],
    soak: dict[str, float],
) -> dict:
    """Write compact browser telemetry and return the in-memory summary."""
    output.parent.mkdir(parents=True, exist_ok=True)
    time_s = np.arange(len(descent["altitude_m"]), dtype=float) * 0.25
    summary = {
        "schema_version": 1,
        "seed": seed,
        "controls": {
            "wind_shear": wind_shear,
            "cadence": cadence,
            "reserve_fuel": reserve_fuel,
        },
        "descent": {
            "landed": bool(descent["landed"]),
            "downrange_error_m": float(descent["downrange_error_m"]),
            "peak_dynamic_pressure_pa": float(np.max(descent["dynamic_pressure_pa"])),
            "peak_heating_mw_m2": float(np.max(descent["heating_mw_m2"])),
            "time_s": time_s.tolist(),
            "altitude_m": np.asarray(descent["altitude_m"]).tolist(),
            "mach": np.asarray(descent["mach"]).tolist(),
            "dynamic_pressure_pa": np.asarray(descent["dynamic_pressure_pa"]).tolist(),
            "heating_mw_m2": np.asarray(descent["heating_mw_m2"]).tolist(),
        },
        "dispersion": {
            "points_m": np.asarray(dispersion["points_m"]).tolist(),
            "covariance": np.asarray(dispersion["covariance"]).tolist(),
            "ellipse_axes_m": np.asarray(dispersion["ellipse_axes_m"]).tolist(),
        },
        "turnaround": {key: float(value) for key, value in turnaround_metrics.items()},
        "economics": [
            {"cadence": cadence, "failure": failure, "cost_usd_per_kg": cost}
            for (cadence, failure), cost in sorted(costs.items())
        ],
        "reserve_trade": [
            {"reserve_fraction": reserve, "payload_kg": payload}
            for reserve, payload in reserve_trade
        ],
        "abort_trade": [
            {"target_m": target, "error_m": error, "landed": landed}
            for target, error, landed in abort_trade
        ],
        "thermal_soak": {key: float(value) for key, value in soak.items()},
    }
    output.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary
