"""Interactive Streamlit demonstration for rlv-rapid-turnaround-sim."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from src.descent import DescentConfig, abort_downrange_trade, monte_carlo_landing, simulate_descent
from src.economics import EconomicConfig, cost_sensitivity
from src.plots import (
    save_cost_sensitivity,
    save_dispersion,
    save_flight_envelope,
    save_turnaround_gantt,
)
from src.turnaround import TurnaroundConfig, simulate_turnaround
from src.vehicle import StageConfig, VehicleConfig, payload_reserve_trade, thermal_soak


ASSETS = Path(__file__).resolve().parent / "assets"


st.set_page_config(
    page_title="Reusable Launch Vehicle Trade Study",
    page_icon="🚀",
    layout="wide",
)
st.title("Reusable Launch Vehicle Trade Study")
st.caption("Interactive screening model for reserve, TPS, descent, turnaround, and economics.")

with st.sidebar:
    st.header("Scenario controls")
    seed = st.number_input("Deterministic seed", min_value=0, max_value=2**32 - 1, value=2024)
    monte_carlo_runs = st.slider("Monte Carlo runs", 50, 1000, 200, 50)
    flights = st.slider("Turnaround cycles", 5, 100, 30, 5)
    reserve_max = st.slider("Maximum propellant reserve", 0.0, 0.30, 0.10, 0.01)
    inspection_servers = st.slider("Inspection gates", 1, 8, 3)
    inspection_failure = st.slider("Inspection failure rate", 0.0, 0.30, 0.08, 0.01)
    annual_cadence = st.slider("Annual flight cadence", 12, 60, 24, 6)

tab1, tab2, tab3, tab4 = st.tabs(
    ["Reserve & TPS", "Descent & Catch", "Turnaround", "Economics"]
)

with tab1:
    vehicle = VehicleConfig(
        first_stage=StageConfig(
            "first", 180000.0, 0.10, 0.05, 8.0, 80.0,
            reserve_fraction=float(reserve_max),
        ),
        second_stage=StageConfig(
            "second", 80000.0, 0.14, 0.05, 12.0, 45.0,
            reserve_fraction=0.05,
        ),
        payload_kg=15000.0,
    )
    reserve_points = tuple(i * reserve_max / 10 for i in range(11))
    reserve_trade = payload_reserve_trade(15000.0, 180.0, reserve_points)

    left, right = st.columns(2)
    with left:
        st.subheader("Propellant reserve vs. payload")
        st.line_chart(
            {
                "Reserve fraction": [x for x, _ in reserve_trade],
                "Payload kg": [y for _, y in reserve_trade],
            },
            x="Reserve fraction",
            y="Payload kg",
        )
    with right:
        st.subheader("Vehicle mass balance")
        st.metric("Gross wet mass", f"{vehicle.total_wet_mass_kg:,.0f} kg")
        st.metric("Dry mass allocation", f"{vehicle.total_dry_mass_kg:,.0f} kg")
        st.metric(
            "First-stage usable propellant",
            f"{vehicle.first_stage.usable_propellant_kg:,.0f} kg",
        )

    soak = thermal_soak(600.0, 80.0, 700.0, 550000.0)
    st.subheader("TPS thermal soak")
    c1, c2, c3 = st.columns(3)
    c1.metric("Absorbed energy", f"{soak['absorbed_kj_m2']:,.0f} kJ/m²")
    c2.metric("Tile capacity", f"{soak['tile_capacity_kj_m2']:,.0f} kJ/m²")
    c3.metric("Soak utilization", f"{soak['utilization']:.1%}")

with tab2:
    descent_cfg = DescentConfig()
    descent = simulate_descent(descent_cfg, seed=int(seed))
    dispersion = monte_carlo_landing(
        descent_cfg,
        runs=int(monte_carlo_runs),
        seed=int(seed),
    )
    abort_trade = abort_downrange_trade(
        descent_cfg,
        (0.0, 2500.0, 5000.0, 10000.0),
        seed=int(seed),
    )

    ASSETS.mkdir(parents=True, exist_ok=True)
    save_flight_envelope(descent, ASSETS / "flight-envelope-live.png")
    save_dispersion(dispersion, ASSETS / "landing-dispersion-live.png")
    st.image(str(ASSETS / "flight-envelope-live.png"), use_container_width=True)

    st.subheader("Abort-to-downrange contingency")
    st.table(
        [
            {
                "Target downrange m": target,
                "Absolute error m": round(error, 1),
                "Terminal state": "landed" if landed else "terminated",
            }
            for target, error, landed in abort_trade
        ]
    )
    st.image(str(ASSETS / "landing-dispersion-live.png"), use_container_width=True)

with tab3:
    turnaround_cfg = TurnaroundConfig(
        inspection_servers=int(inspection_servers),
        inspection_failure_probability=float(inspection_failure),
    )
    events, metrics = simulate_turnaround(
        flights=int(flights),
        cfg=turnaround_cfg,
        seed=int(seed),
    )
    save_turnaround_gantt(events, metrics, ASSETS / "turnaround-gantt-live.png")

    c1, c2, c3 = st.columns(3)
    c1.metric("Mean turnaround", f"{metrics['mean_turnaround_hr']:.1f} hr")
    c2.metric(
        "Pad utilization",
        f"{metrics['pad_utilization']:.1%}",
    )
    c3.metric(
        "Throughput",
        f"{metrics['mean_throughput_flights_per_hr']:.3f} flights/hr",
    )
    st.image(str(ASSETS / "turnaround-gantt-live.png"), use_container_width=True)

with tab4:
    economic_cfg = EconomicConfig(
        annual_flights=int(annual_cadence),
        inspection_failure_probability=float(inspection_failure),
    )
    costs = cost_sensitivity(
        economic_cfg,
        cadences=(12, 24, 36, 48, 60),
        failures=(0.02, float(inspection_failure), 0.15),
    )
    save_cost_sensitivity(costs, ASSETS / "cost-sensitivity-live.png")
    st.image(str(ASSETS / "cost-sensitivity-live.png"), use_container_width=True)

    st.subheader("Selected operating point")
    cost = economic_cfg.vehicle_recurrable_cost_musd
    st.metric(
        "Cost per kg",
        f"${cost_sensitivity(economic_cfg, (annual_cadence,), (inspection_failure,))[(annual_cadence, inspection_failure)]:,.0f}/kg",
    )

st.divider()
st.caption(
    "This dashboard is a reduced-order research demonstrator. "
    "It does not constitute vehicle qualification, operational procedure, or safety evidence."
)
