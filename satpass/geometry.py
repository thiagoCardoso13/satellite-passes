"""Frames and look angles. Positions are kilometres; times are Julian dates (UTC taken as UT1).

Polar motion and UT1-UTC are ignored: both are far below the error of the orbital elements.
"""

from dataclasses import dataclass
from datetime import UTC, datetime

import numpy as np
from sgp4.api import Satrec

EARTH_RADIUS_KM = 6378.137
FLATTENING = 1 / 298.257223563
AU_KM = 149_597_870.7
UNIX_EPOCH_JD = 2440587.5


def julian(when: datetime) -> float:
    return UNIX_EPOCH_JD + when.timestamp() / 86400


def from_julian(jd: float) -> datetime:
    return datetime.fromtimestamp((jd - UNIX_EPOCH_JD) * 86400, UTC)


def gmst(jd: np.ndarray) -> np.ndarray:
    """Greenwich mean sidereal time in radians (IAU 1982)."""
    t = (jd - 2451545.0) / 36525
    seconds = 67310.54841 + (876600 * 3600 + 8640184.812866) * t + 0.093104 * t**2 - 6.2e-6 * t**3
    return np.radians((seconds % 86400) / 240)


def teme_to_ecef(position: np.ndarray, jd: np.ndarray) -> np.ndarray:
    theta = gmst(jd)
    cos, sin = np.cos(theta), np.sin(theta)
    x, y, z = position[..., 0], position[..., 1], position[..., 2]
    return np.stack([cos * x + sin * y, -sin * x + cos * y, z], axis=-1)


def propagate(satrec: Satrec, jd: np.ndarray) -> np.ndarray:
    """TEME positions for an array of Julian dates; NaN where SGP4 fails (e.g. decayed)."""
    whole = np.floor(jd - 0.5) + 0.5
    errors, position, _ = satrec.sgp4_array(whole, jd - whole)
    position[errors != 0] = np.nan
    return position


@dataclass(frozen=True)
class Observer:
    latitude: float  # degrees, geodetic WGS84
    longitude: float
    altitude_m: float = 0

    def ecef(self) -> np.ndarray:
        lat, lon = np.radians(self.latitude), np.radians(self.longitude)
        e2 = FLATTENING * (2 - FLATTENING)
        n = EARTH_RADIUS_KM / np.sqrt(1 - e2 * np.sin(lat) ** 2)
        h = self.altitude_m / 1000
        return np.array(
            [
                (n + h) * np.cos(lat) * np.cos(lon),
                (n + h) * np.cos(lat) * np.sin(lon),
                (n * (1 - e2) + h) * np.sin(lat),
            ]
        )

    def enu_basis(self) -> np.ndarray:
        lat, lon = np.radians(self.latitude), np.radians(self.longitude)
        return np.array(
            [
                [-np.sin(lon), np.cos(lon), 0],
                [-np.sin(lat) * np.cos(lon), -np.sin(lat) * np.sin(lon), np.cos(lat)],
                [np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)],
            ]
        )

    def look(self, target_ecef: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Azimuth (degrees from north, clockwise), elevation (degrees, no refraction), range (km)."""
        enu = (target_ecef - self.ecef()) @ self.enu_basis().T
        distance = np.linalg.norm(enu, axis=-1)
        azimuth = np.degrees(np.arctan2(enu[..., 0], enu[..., 1])) % 360
        elevation = np.degrees(np.arcsin(enu[..., 2] / distance))
        return azimuth, elevation, distance


def sun_position(jd: np.ndarray) -> np.ndarray:
    """Low precision solar position (Astronomical Almanac), about 0.01 degrees, equator of date."""
    n = jd - 2451545.0
    mean_longitude = 280.460 + 0.9856474 * n
    anomaly = np.radians(357.528 + 0.9856003 * n)
    ecliptic = np.radians(mean_longitude + 1.915 * np.sin(anomaly) + 0.020 * np.sin(2 * anomaly))
    obliquity = np.radians(23.439 - 4e-7 * n)
    distance = (1.00014 - 0.01671 * np.cos(anomaly) - 0.00014 * np.cos(2 * anomaly)) * AU_KM
    return np.stack(
        [
            distance * np.cos(ecliptic),
            distance * np.cos(obliquity) * np.sin(ecliptic),
            distance * np.sin(obliquity) * np.sin(ecliptic),
        ],
        axis=-1,
    )


def is_sunlit(position: np.ndarray, sun: np.ndarray) -> np.ndarray:
    """Cylindrical Earth shadow: dark when behind the Earth and within one radius of the axis."""
    direction = sun / np.linalg.norm(sun, axis=-1, keepdims=True)
    along = np.sum(position * direction, axis=-1)
    across = np.linalg.norm(position - along[..., None] * direction, axis=-1)
    return (along > 0) | (across > EARTH_RADIUS_KM)


def ground_point(ecef: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Geodetic latitude and longitude (degrees) and altitude (km) below a position."""
    x, y, z = ecef[..., 0], ecef[..., 1], ecef[..., 2]
    e2 = FLATTENING * (2 - FLATTENING)
    p = np.hypot(x, y)
    lat = np.arctan2(z, p * (1 - e2))
    for _ in range(5):
        n = EARTH_RADIUS_KM / np.sqrt(1 - e2 * np.sin(lat) ** 2)
        lat = np.arctan2(z + e2 * n * np.sin(lat), p)
    n = EARTH_RADIUS_KM / np.sqrt(1 - e2 * np.sin(lat) ** 2)
    altitude = p * np.cos(lat) + z * np.sin(lat) - n * (1 - e2 * np.sin(lat) ** 2)
    return np.degrees(lat), np.degrees(np.arctan2(y, x)), altitude
