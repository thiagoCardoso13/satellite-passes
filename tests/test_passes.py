from datetime import UTC, datetime, timedelta

import pytest

from satpass.geometry import Observer
from satpass.passes import find_passes
from satpass.validation import compare

ISS = 25544
ELCHE = Observer(38.2669, -0.6985, 86)
START = datetime(2026, 12, 7, tzinfo=UTC)


@pytest.fixture(scope="module")
def passes(satellites):
    return find_passes(satellites[ISS].satrec, ELCHE, START, START + timedelta(days=5))


def test_passes_are_ordered_and_consistent(passes):
    assert len(passes) > 10
    for found in passes:
        assert found.rise.time < found.culmination.time < found.set.time
        assert found.rise.elevation == pytest.approx(10, abs=0.01)
        assert found.set.elevation == pytest.approx(10, abs=0.01)
        assert found.culmination.elevation >= max(p.elevation for p in found.track) - 1e-3
    assert all(a.set.time < b.rise.time for a, b in zip(passes, passes[1:], strict=False))


def test_visibility_needs_darkness(passes):
    # 10:00 to 15:00 UTC is broad daylight in Elche in December.
    assert not any(p.visible for p in passes if 10 <= p.rise.time.hour < 15)
    assert any(p.visible for p in passes)


def test_higher_threshold_gives_fewer_passes(satellites, passes):
    high = find_passes(satellites[ISS].satrec, ELCHE, START, START + timedelta(days=5), 40)
    assert 0 < len(high) < len(passes)


def test_a_satellite_that_never_rises_here_has_no_passes(satellites):
    pole = Observer(89.9, 0)
    assert find_passes(satellites[ISS].satrec, pole, START, START + timedelta(days=1)) == []


def test_agrees_with_skyfield(satellites):
    sample = [satellites[key] for key in sorted(satellites)[::12]] + [satellites[ISS]]
    observers = [ELCHE, Observer(69.65, 18.96), Observer(-33.87, 151.21)]
    result = compare(sample, observers, START, days=2)
    assert result.matched > 200
    assert (result.missed, result.extra) == (0, 0)
    assert max(result.rise + result.set) < 1.0  # seconds
    assert max(result.elevation) < 0.1  # degrees
