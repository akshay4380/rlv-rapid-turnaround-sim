# RLV Rapid Turnaround Simulator

[![Live mission theater](https://img.shields.io/badge/live-mission_theater-1f6feb)](https://akshay4380.github.io/rlv-rapid-turnaround-sim/demo/)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776ab)](https://www.python.org/)

A reproducible, minimal-fidelity engineering trade study for a reusable
two-stage launch vehicle. It models terminal powered descent, aerodynamic
envelope, catch dispersion, turnaround gates, reserve propellant, and cost
per kilogram to LEO. It is a screening tool, not a flight certification model.

Quick start:

```bash
python -m pip install -e ".[test]" && python -m src.cli export-demo --seed 42
python -m http.server 4173 --directory demo
```

Open `http://localhost:4173`.

## Architecture

```mermaid
flowchart LR
  CLI[Python CLI] --> Vehicle[Vehicle sizing]
  CLI --> Descent[3-DOF / 6-Dof screen]
  CLI --> Turnaround[Discrete-event queue]
  CLI --> Economics[Cost sensitivity]
  Vehicle --> JSON[Compact telemetry JSON]
  Descent --> JSON
  Turnaround --> JSON
  Economics --> JSON
  CLI --> PNG[High-DPI assets]
  JSON --> Dashboard[Static browser demo]
  PNG --> Dashboard
```

## Governing equations

Mass balance:

$$
m_{wet}=m_{dry}+m_{prop},\qquad
m_{reserve}=f_r m_{prop},\qquad
m_{usable}=m_{prop}-m_{reserve}.
$$

Structural margin and TPS reserve are represented as additions to baseline
dry mass:

$$
m_{structural}=f_s m_{dry},\qquad m_{TPS}=\rho_{TPS}A_{ref}.
$$

The lumped TPS soak screen is

$$
E''=\dot q_{peak}t_{exposed},\qquad
\eta_{TPS}=E''/C''_{TPS}.
$$

The planar powered-descent model integrates

$$
\dot x=v\cos\gamma,\qquad
\dot h=v\sin\gamma,
$$

$$
\dot v=\frac{T_{\min}+u(T_{\max}-T_{\min})}{m}\cos\theta
-\frac{D}{m}-g\sin\gamma,
$$

with

$$
D=qC_DA,\qquad q={1\over2}\rho v_r^2,\qquad
\rho(h)=\rho_0e^{-h/H}.
$$

Wind shear enters relative velocity. The default gust model draws independent
gusts at each integration step. For correlated gusts, select
`gust_model="ar1"` in `DescentConfig` or use `--gust-model ar1` with the CLI.
The optional AR(1) process has a configurable correlation time `gust_tau_s`.
Heating is a screening surrogate: $\dot q\propto\sqrt{\rho}v^3$, and Mach is $v/a$.

Turnaround stages use exponential service times and one server-free-time heap
per gate. For stage $s$, utilization is

$$
U_s={\sum_i(t_{end,i}-t_{start,i})\over N_sT_{horizon}}.
$$

The economics model is

$$
C/kg=
\frac{C_{development}/(N_{vehicles}N_{life})+
C_{recurrent}+C_{refurb}+C_{pad}+C_{failure}p_{inspection}}
{m_{payload,realized}}.
$$

## Assumptions and flight-physics limits

- Earth-fixed 3-DOF point-mass dynamics cover only the terminal return interval.
- The 6-DOF mode retains three attitude channels in a screening wrapper. It
  does not integrate full rigid-body inertia, quaternions, engine-side
  structural loads, or aeroelastic effects.
- Constant Isp, drag coefficient, density scale height, and reference area are
  assumed.
- Flat-Earth downrange/crossrange catch approximation.
- Pitch-limited thrust vectoring and a configurable bounded throttle.
- Exponential refurbishment durations, independent draws, and no supply-chain
  lead times.
- Inspection gates screen for failure probability but do not model bay
  scheduling, hidden defect covariance, or range-certification delays.
- No full atmospheric gust spectra, turbulence intensity, wake interaction,
  engine-out behavior, plume effects, propellant slosh, or landing-surface
  dynamics.
- Orbital second-stage aerocapture and sea/land range choices are represented
  only through payload, mass, economics, and abort-downrange placeholders.

## Installation

```bash
python -m pip install -e ".[test]"
```

## CLI

```bash
python -m src.cli simulate --seed 42
python -m src.cli monte-carlo --seed 42 --runs 500 --out assets
python -m src.cli export-demo --seed 42 --runs 200 --flights 30
python -m src.cli report --seed 42 --runs 200 --flights 30
```

Console entry point:

```bash
rlv-sim simulate --seed 42
```

## Generated outputs

`simulate` and `export-demo` generate:

- `assets/flight-envelope.png`: altitude, Mach, dynamic pressure, and heating
- `assets/landing-dispersion.png`: catch dispersion covariance ellipse
- `assets/turnaround-gantt.png`: refurbishment and pad recycling schedule
- `assets/cost-sensitivity.png`: cadence and inspection-failure sensitivity
- `demo/data/scenario_summary.json`: compact telemetry consumed by the web demo

## Static interactive demo

Serve the repository over HTTP because browsers do not guarantee `fetch` from
`file://` paths:

```bash
python -m src.cli export-demo --seed 42
python -m http.server 4173 --directory demo
```

Open `http://localhost:4173`. The current demo is a cinematic mission theater:

- Autonomous launch, ascent, stage separation, upper-stage orbit, satellite
  deployment, atmospheric entry, powered reentry, and landing/catch sequence.
- Live mission elapsed time, altitude, velocity, Mach, dynamic pressure,
  heating, propulsion, guidance, TVC, and TPS indicators.
- Pause, restart, 0.5x–4x playback, and timeline scrub controls.
- Wind shear, annual cadence, and reserve-fuel sliders.
- Mission-reuse, turnaround, catch-dispersion, and cost-per-kg telemetry.

The animation and charts use the generated
`demo/data/scenario_summary.json`, so sliders, labels, and flight data remain
linked to the reproducible seed.

## GitHub Pages deployment

The repository includes `.github/workflows/pages.yml`, which deploys the
repository root to GitHub Pages. In GitHub, open **Settings > Pages**, select
**GitHub Actions** as the source, and run or push the workflow. The mission
theater will be available at:

<https://akshay4380.github.io/rlv-rapid-turnaround-sim/demo/>

## Verification

```bash
pytest
python -m src.cli simulate --seed 42
```
