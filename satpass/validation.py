"""Compare the pass search with Skyfield, an independent implementation. Needs the ``dev`` extra."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from skyfield.api import EarthSatellite, load, wgs84

from satpass.data import Satellite
from satpass.geometry import Observer
from satpass.passes import find_passes


@dataclass
class Comparison:
    matched: int = 0
    missed: int = 0  # in the reference, not found here
    extra: int = 0
    rise: list[float] = field(default_factory=list)  # absolute differences, seconds
    set: list[float] = field(default_factory=list)
    elevation: list[float] = field(default_factory=list)  # degrees


def compare(
    satellites: list[Satellite],
    observers: list[Observer],
    start: datetime,
    days: float,
    min_elevation: float = 10,
) -> Comparison:
    timescale = load.timescale()
    result = Comparison()
    end = start + timedelta(days=days)
    for satellite in satellites:
        body = EarthSatellite.from_satrec(satellite.satrec, timescale)
        for observer in observers:
            place = wgs84.latlon(observer.latitude, observer.longitude, observer.altitude_m)
            times, events = body.find_events(
                place, timescale.from_datetime(start), timescale.from_datetime(end), min_elevation
            )
            reference, current = [], {}
            for time, event in zip(times, events, strict=True):
                elevation = (body - place).at(time).altaz()[0].degrees
                if event == 0:
                    current = {"rise": time.utc_datetime()}
                elif event == 1 and current:
                    if elevation > current.get("elevation", -90):
                        current |= {"elevation": elevation, "top": time.utc_datetime()}
                elif event == 2 and "top" in current:
                    reference.append(current | {"set": time.utc_datetime()})
                    current = {}

            unused = find_passes(satellite.satrec, observer, start, end, min_elevation)
            for expected in reference:
                match = next((p for p in unused if p.rise.time < expected["top"] < p.set.time), None)
                # Passes that barely clear the threshold may exist in one implementation only.
                if match is None:
                    result.missed += expected["elevation"] > min_elevation + 0.05
                    continue
                unused.remove(match)
                result.matched += 1
                result.rise.append(abs((match.rise.time - expected["rise"]).total_seconds()))
                result.set.append(abs((match.set.time - expected["set"]).total_seconds()))
                result.elevation.append(abs(match.culmination.elevation - expected["elevation"]))
            result.extra += sum(p.culmination.elevation > min_elevation + 0.05 for p in unused)
    return result
