"""Pass search: coarse sampling to bracket events, then refinement to under a tenth of a second."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

import numpy as np
from sgp4.api import Satrec

from satpass import geometry as g

STEP_SECONDS = 30
TOLERANCE_DAYS = 0.05 / 86400
DARK_SKY_SUN_ELEVATION = -6  # civil twilight


@dataclass(frozen=True)
class Point:
    time: datetime
    azimuth: float
    elevation: float
    range_km: float
    sunlit: bool


@dataclass(frozen=True)
class Pass:
    rise: Point
    culmination: Point
    set: Point
    visible: bool  # sunlit satellite over a dark sky at some moment of the pass
    track: tuple[Point, ...]


def _points(satrec: Satrec, observer: g.Observer, jd: np.ndarray) -> list[Point]:
    teme = g.propagate(satrec, jd)
    azimuth, elevation, distance = observer.look(g.teme_to_ecef(teme, jd))
    sunlit = g.is_sunlit(teme, g.sun_position(jd))
    return [
        Point(g.from_julian(t), float(a), float(e), float(d), bool(s))
        for t, a, e, d, s in zip(jd, azimuth, elevation, distance, sunlit, strict=True)
    ]


def _maximum(f: Callable[[float], float], low: float, high: float) -> float:
    ratio = (5**0.5 - 1) / 2
    while high - low > TOLERANCE_DAYS:
        a, b = high - ratio * (high - low), low + ratio * (high - low)
        if f(a) > f(b):
            high = b
        else:
            low = a
    return (low + high) / 2


def _crossing(f: Callable[[float], float], below: float, above: float) -> float:
    while abs(above - below) > TOLERANCE_DAYS:
        middle = (below + above) / 2
        if f(middle) > 0:
            above = middle
        else:
            below = middle
    return (below + above) / 2


def _dark(observer: g.Observer, jd: np.ndarray) -> np.ndarray:
    _, elevation, _ = observer.look(g.teme_to_ecef(g.sun_position(jd), jd))
    return elevation < DARK_SKY_SUN_ELEVATION


def find_passes(
    satrec: Satrec, observer: g.Observer, start: datetime, end: datetime, min_elevation: float = 10
) -> list[Pass]:
    """Passes culminating above ``min_elevation`` with rise and set at that elevation.

    A pass already in progress at ``start``, or still in progress at ``end``, is left out.
    """
    step = STEP_SECONDS / 86400
    jd = np.arange(g.julian(start), g.julian(end) + step, step)
    _, elevation, _ = observer.look(g.teme_to_ecef(g.propagate(satrec, jd), jd))

    def height(t: float) -> float:
        moment = np.array([t])
        _, value, _ = observer.look(g.teme_to_ecef(g.propagate(satrec, moment), moment))
        return float(value[0]) - min_elevation

    inner = elevation[1:-1]
    peaks = np.flatnonzero((inner >= elevation[:-2]) & (inner > elevation[2:])) + 1
    below = np.flatnonzero(elevation <= min_elevation)

    passes: list[Pass] = []
    last_set = -np.inf
    for peak in peaks:
        top = _maximum(height, jd[peak - 1], jd[peak + 1])
        if height(top) <= 0 or top <= last_set:
            continue
        before = below[(below < peak)]
        after = below[(below > peak)]
        if not len(before) or not len(after):
            continue
        rise = _crossing(height, jd[before[-1]], top)
        fall = _crossing(height, jd[after[0]], top)
        last_set = fall
        samples = np.linspace(rise, fall, max(int((fall - rise) / (10 / 86400)), 2) + 1)
        track = _points(satrec, observer, samples)
        first, highest, last = _points(satrec, observer, np.array([rise, top, fall]))
        lit = np.array([point.sunlit for point in track])
        visible = bool(np.any(lit & _dark(observer, samples)))
        passes.append(Pass(first, highest, last, visible, tuple(track)))
    return passes
