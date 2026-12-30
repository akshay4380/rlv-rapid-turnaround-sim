import pytest

from turnaround import TurnaroundConfig, simulate_turnaround


def test_turnaround_queue_invariants():
    events, metrics = simulate_turnaround(20, TurnaroundConfig(), seed=8)
    assert len(events) == 20 * 5
    for event in events:
        assert event.end_hr >= event.start_hr
        assert event.server >= 0
    assert 0 <= metrics["pad_utilization"] <= 1


def test_turnaround_determinism():
    cfg = TurnaroundConfig()
    a = simulate_turnaround(10, cfg, 99)
    b = simulate_turnaround(10, cfg, 99)
    assert a[0][0] == b[0][0]
    assert a[1] == b[1]


@pytest.mark.parametrize("flights", [-1])
def test_turnaround_bounds(flights):
    with pytest.raises(ValueError):
        simulate_turnaround(flights)
