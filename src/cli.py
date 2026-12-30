"""Command-line interface for the reusable-launch-vehicle simulation."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

try:
    from .descent import DescentConfig, abort_downrange_trade, monte_carlo_landing, simulate_descent
    from .economics import EconomicConfig, cost_sensitivity
    from .plots import (
        export_demo_data,
        save_cost_sensitivity,
        save_dispersion,
        save_flight_envelope,
        save_turnaround_gantt,
    )
    from .turnaround import TurnaroundConfig, simulate_turnaround
    from .vehicle import StageConfig, VehicleConfig, payload_reserve_trade, thermal_soak
except ImportError:
    from descent import DescentConfig, abort_downrange_trade, monte_carlo_landing, simulate_descent
    from economics import EconomicConfig, cost_sensitivity
    from plots import (
        export_demo_data,
        save_cost_sensitivity,
        save_dispersion,
        save_flight_envelope,
        save_turnaround_gantt,
    )
    from turnaround import TurnaroundConfig, simulate_turnaround
    from vehicle import StageConfig, VehicleConfig, payload_reserve_trade, thermal_soak


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rlv-sim",
        description="Reproducible reusable-launch-vehicle screening model",
    )
    sub = parser.add_subcommands() if hasattr(parser, "add_subcommands") else parser.add_subparsers(
        dest="command", required=True
    )
    if isinstance(sub, argparse.ArgumentParser):
        sub = sub.add_subparsers(dest="command", required=True)

    for name in ("simulate", "monte-carlo", "export-demo", "report"):
        if isinstance(sub, argparse._SubParsersAction):
            sub.add_parser(name)

    if isinstance(sub, argparse._SubParsersAction):
        for command in sub.choices.values():
            command.add_argument("--seed", type=int, default=2024)
        sub.choices["simulate"].add_argument("--runs", type=int, default=200)
        sub.choices["simulate"].add_argument("--flights", type=int, default=30)
        sub.choices["simulate"].add_argument("--out", type=Path, default=Path("assets"))
        sub.choices["simulate"].add_argument("--reserve-max", type=float, default=0.10)
        sub.choices["simulate"].add_argument("--wind-shear", type=float, default=2.0)
        sub.choices["simulate"].add_argument("--gust-model", choices=("white", "ar1"), default="white")
        sub.choices["simulate"].add_argument("--gust-tau", type=float, default=5.0)
        sub.choices["monte-carlo"].add_argument("--runs", type=int, default=200)
        sub.choices["monte-carlo"].add_argument("--wind-sigma", type=float, default=15.0)
        sub.choices["monte-carlo"].add_argument("--out", type=Path, default=Path("assets"))
        sub.choices["monte-carlo"].add_argument("--gust-model", choices=("white", "ar1"), default="white")
        sub.choices["monte-carlo"].add_argument("--gust-tau", type=float, default=5.0)
        sub.choices["export-demo"].add_argument("--runs", type=int, default=200)
        sub.choices["export-demo"].add_argument("--flights", type=int, default=30)
        sub.choices["export-demo"].add_argument("--out", type=Path, default=Path("demo/data"))
        sub.choices["export-demo"].add_argument("--assets-out", type=Path, default=Path("assets"))
        sub.choices["export-demo"].add_argument("--reserve-fuel", type=float, default=0.05)
        sub.choices["export-demo"].add_argument("--cadence", type=int, default=24)
        sub.choices["export-demo"].add_argument("--wind-shear", type=float, default=2.0)
        sub.choices["export-demo"].add_argument("--gust-model", choices=("white", "ar1"), default="white")
        sub.choices["export-demo"].add_argument("--gust-tau", type=float, default=5.0)
        sub.choices["report"].add_argument("--runs", type=int, default=200)
        sub.choices["report"].add_argument("--flights", type=int, default=30)
        sub.choices["report"].add_argument("--gust-model", choices=("white", "ar1"), default="white")
        sub.choices["report"].add_argument("--gust-tau", type=float, default=5.0)
    return parser


def _scenario(args: argparse.Namespace) -> tuple[
    StageConfig,
    DescentConfig,
    TurnaroundConfig,
    EconomicConfig,
]:
    reserve = getattr(args, "reserve_fuel", getattr(args, "reserve_max", 0.05))
    wind_shear = getattr(args, "wind_shear", 2.0)
    vehicle = StageConfig(
        "first", 180000.0, 0.10, 0.05, 8.0, 80.0,
        reserve_fraction=float(reserve),
    )
    return (
        vehicle,
        DescentConfig(
            wind_shear_m_s_per_km=float(wind_shear),
            gust_model=getattr(args, "gust_model", "white"),
            gust_tau_s=float(getattr(args, "gust_tau", 5.0)),
        ),
        TurnaroundConfig(),
        EconomicConfig(annual_flights=int(getattr(args, "cadence", 24))),
    )


def _run_scenario(args: argparse.Namespace) -> dict:
    first, descent_cfg, turnaround_cfg, economic_cfg = _scenario(args)
    vehicle = VehicleConfig(
        first_stage=first,
        second_stage=StageConfig(
            "second", 80000.0, 0.14, 0.05, 12.0, 45.0, reserve_fraction=0.05
        ),
        payload_kg=15000.0,
    )
    reserve_max = getattr(args, "reserve_max", 0.10)
    reserve_points = tuple(i * reserve_max / 10 for i in range(11))
    reserve_trade = payload_reserve_trade(vehicle.payload_kg, 180.0, reserve_points)
    descent = simulate_descent(descent_cfg, seed=args.seed)
    dispersion = monte_carlo_landing(
        descent_cfg,
        runs=getattr(args, "runs", 200),
        seed=args.seed,
    )
    events, turnaround_metrics = simulate_turnaround(
        flights=getattr(args, "flights", 30),
        cfg=turnaround_cfg,
        seed=args.seed,
    )
    costs = cost_sensitivity(
        economic_cfg,
        cadences=(12, 24, 36, 48, 60),
        failures=(0.02, 0.08, 0.15),
    )
    soak = thermal_soak(600.0, 80.0, 700.0, 550000.0)
    abort_trade = abort_downrange_trade(
        descent_cfg,
        (0.0, 2500.0, 5000.0, 10000.0),
        seed=args.seed,
    )
    return {
        "vehicle": vehicle,
        "reserve_trade": reserve_trade,
        "descent": descent,
        "dispersion": dispersion,
        "events": events,
        "turnaround_metrics": turnaround_metrics,
        "costs": costs,
        "soak": soak,
        "abort_trade": abort_trade,
    }


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "monte-carlo":
        cfg = DescentConfig(
            gust_model=args.gust_model,
            gust_tau_s=args.gust_tau,
        )
        dispersion = monte_carlo_landing(
            cfg,
            runs=args.runs,
            seed=args.seed,
            wind_sigma_m_s=args.wind_sigma,
        )
        args.out.mkdir(parents=True, exist_ok=True)
        save_dispersion(dispersion, args.out / "landing-dispersion.png")
        print(json.dumps({"runs": args.runs, "points": dispersion["points_m"].tolist()}))
        return 0

    if args.command == "export-demo":
        scenario = _run_scenario(args)
        args.out.mkdir(parents=True, exist_ok=True)
        args.assets_out.mkdir(parents=True, exist_ok=True)
        save_flight_envelope(scenario["descent"], args.assets_out / "flight-envelope.png")
        save_turnaround_gantt(
            scenario["events"],
            scenario["turnaround_metrics"],
            args.assets_out / "turnaround-gantt.png",
        )
        save_dispersion(scenario["dispersion"], args.assets_out / "landing-dispersion.png")
        save_cost_sensitivity(scenario["costs"], args.assets_out / "cost-sensitivity.png")
        export_demo_data(
            args.out / "scenario_summary.json",
            seed=args.seed,
            wind_shear=args.wind_shear,
            cadence=args.cadence,
            reserve_fuel=args.reserve_fuel,
            descent=scenario["descent"],
            dispersion=scenario["dispersion"],
            turnaround_metrics=scenario["turnaround_metrics"],
            costs=scenario["costs"],
            reserve_trade=scenario["reserve_trade"],
            abort_trade=scenario["abort_trade"],
            soak=scenario["soak"],
        )
        print(f"Demo data: {args.out / 'scenario_summary.json'}")
        return 0

    scenario = _run_scenario(args)
    if args.command == "simulate":
        args.out.mkdir(parents=True, exist_ok=True)
        save_flight_envelope(scenario["descent"], args.out / "flight-envelope.png")
        save_turnaround_gantt(
            scenario["events"],
            scenario["turnaround_metrics"],
            args.out / "turnaround-gantt.png",
        )
        save_dispersion(scenario["dispersion"], args.out / "landing-dispersion.png")
        save_cost_sensitivity(scenario["costs"], args.out / "cost-sensitivity.png")
        export_demo_data(
            Path("demo/data/scenario_summary.json"),
            seed=args.seed,
            wind_shear=args.wind_shear,
            cadence=int(args.reserve_max * 240) if args.reserve_max else 24,
            reserve_fuel=args.reserve_max,
            descent=scenario["descent"],
            dispersion=scenario["dispersion"],
            turnaround_metrics=scenario["turnaround_metrics"],
            costs=scenario["costs"],
            reserve_trade=scenario["reserve_trade"],
            abort_trade=scenario["abort_trade"],
            soak=scenario["soak"],
        )
        print("Mass balance (kg):", scenario["vehicle"].mass_balance())
        print("Reserve/payload trade:", scenario["reserve_trade"])
        print("TPS soak:", scenario["soak"])
        print("Turnaround metrics:", scenario["turnaround_metrics"])
        print("Abort/downrange trade:", scenario["abort_trade"])
        print("Descent landing:", scenario["descent"]["landed"], scenario["descent"]["downrange_error_m"])
        print("Assets:", ", ".join(str(p) for p in sorted(args.out.glob("*.png"))))
    else:
        print(json.dumps({
            "mass_balance": scenario["vehicle"].mass_balance(),
            "turnaround": scenario["turnaround_metrics"],
            "descent": {
                "landed": scenario["descent"]["landed"],
                "downrange_error_m": scenario["descent"]["downrange_error_m"],
            },
        }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
