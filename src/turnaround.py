"""Discrete-event launch-pad and vehicle refurbishment model."""

from __future__ import annotations

from dataclasses import dataclass
import heapq
import random


@dataclass(frozen=True)
class TurnaroundConfig:
    safing_mean_hr: float = 2.0
    safing_servers: int = 2
    inspection_mean_hr: float = 8.0
    inspection_servers: int = 3
    tile_mean_hr: float = 5.0
    tile_servers: int = 2
    propellant_mean_hr: float = 3.0
    propellant_servers: int = 2
    pad_mean_hr: float = 4.0
    pad_servers: int = 1
    inspection_failure_probability: float = 0.08
    tile_replacement_probability: float = 0.12

    def __post_init__(self) -> None:
        for name, value in vars(self).items():
            if "probability" in name and not 0 <= value <= 1:
                raise ValueError(f"{name} must be in [0, 1]")
            if "servers" in name and value < 1:
                raise ValueError(f"{name} must be at least 1")
            if name.endswith("_mean_hr") and value < 0:
                raise ValueError(f"{name} cannot be negative")


@dataclass
class TurnaroundEvent:
    vehicle: int
    task: str
    start_hr: float
    end_hr: float
    server: int


def _sample(rng: random.Random, mean_hr: float) -> float:
    if mean_hr == 0:
        return 0.0
    return rng.expovariate(1.0 / mean_hr)


def simulate_turnaround(
    flights: int = 30,
    cfg: TurnaroundConfig | None = None,
    seed: int = 11,
) -> tuple[list[TurnaroundEvent], dict[str, float]]:
    """Simulate one independent refurb cycle per flight through the pad queue."""
    if flights < 0:
        raise ValueError("flights cannot be negative")
    cfg = cfg or TurnaroundConfig()
    rng = random.Random(seed)
    events: list[TurnaroundEvent] = []

    # Four serial stages plus a shared pad gate. Each server is represented by
    # a heap of next-free times, guaranteeing no over-capacity server assignment.
    stage_servers = [
        ("safing", cfg.safing_servers, cfg.safing_mean_hr),
        ("inspection", cfg.inspection_servers, cfg.inspection_mean_hr),
        ("tile", cfg.tile_servers, cfg.tile_mean_hr),
        ("propellant", cfg.propellant_servers, cfg.propellant_mean_hr),
        ("pad", cfg.pad_servers, cfg.pad_mean_hr),
    ]
    server_busy = {
        task: [0.0] * servers
        for task, servers, _ in stage_servers
    }
    ready = 0.0
    for vehicle in range(flights):
        arrival = vehicle * 6.0
        for task, servers, mean_hr in stage_servers:
            if task == "tile" and rng.random() >= cfg.tile_replacement_probability:
                mean_hr = 0.0
            elif task == "inspection" and rng.random() < cfg.inspection_failure_probability:
                mean_hr *= 1.5

            # This local queue is intentionally simple: stage entry waits for its
            # least-busy server. ready is the predecessor completion time.
            server = min(range(servers), key=server_busy[task].__getitem__)
            start = max(ready, arrival, server_busy[task][server])
            duration = _sample(rng, mean_hr)
            end = start + duration
            server_busy[task][server] = end
            ready = end
            events.append(TurnaroundEvent(vehicle, task, start, end, server))
        ready = 0.0

    utilization: dict[str, float] = {}
    for task, servers, _ in stage_servers:
        task_events = [e for e in events if e.task == task]
        busy = sum(e.end_hr - e.start_hr for e in task_events)
        horizon = max((e.end_hr for e in task_events), default=0.0)
        utilization[task] = busy / (servers * horizon) if horizon else 0.0

    metrics = {
        "mean_turnaround_hr": sum(
            max(e.end_hr for e in events if e.vehicle == v)
            - min(e.start_hr for e in events if e.vehicle == v)
            for v in range(flights)
        ) / flights if flights else 0.0,
        "mean_throughput_flights_per_hr": flights / max((e.end_hr for e in events), default=1.0),
        **{f"{task}_utilization": value for task, value in utilization.items()},
    }
    return events, metrics
