from datetime import UTC, datetime

import numpy as np
import pytest

from satpass import geometry as g

ELCHE = g.Observer(38.2669, -0.6985, 86)


def test_julian_date_of_j2000():
    assert g.julian(datetime(2000, 1, 1, 12, tzinfo=UTC)) == 2451545.0


def test_julian_round_trip():
    when = datetime(2026, 12, 7, 9, 30, 15, tzinfo=UTC)
    assert abs((g.from_julian(g.julian(when)) - when).total_seconds()) < 1e-3


def test_gmst_at_j2000():
    assert np.degrees(g.gmst(np.array(2451545.0))) == pytest.approx(280.4606, abs=1e-3)


def test_a_point_straight_above_has_elevation_90():
    lat, lon = np.radians(ELCHE.latitude), np.radians(ELCHE.longitude)
    up = np.array([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)])
    _, elevation, distance = ELCHE.look(ELCHE.ecef() + 400 * up)
    assert elevation == pytest.approx(90, abs=1e-4)
    assert distance == pytest.approx(400)


def test_a_point_to_the_north_has_azimuth_zero():
    north = ELCHE.enu_basis()[1]
    azimuth, elevation, _ = ELCHE.look(ELCHE.ecef() + 100 * north)
    assert min(azimuth, 360 - azimuth) == pytest.approx(0, abs=1e-6)
    assert elevation == pytest.approx(0, abs=1e-6)


def test_ground_point_inverts_observer_position():
    lat, lon, altitude = g.ground_point(ELCHE.ecef())
    assert (lat, lon) == pytest.approx((ELCHE.latitude, ELCHE.longitude), abs=1e-8)
    assert altitude == pytest.approx(0.086, abs=1e-6)


@pytest.mark.parametrize(
    "when, declination",
    [(datetime(2026, 6, 21, 12, tzinfo=UTC), 23.44), (datetime(2026, 12, 21, 12, tzinfo=UTC), -23.44)],
)
def test_sun_declination_at_the_solstices(when, declination):
    sun = g.sun_position(np.array(g.julian(when)))
    assert np.degrees(np.arcsin(sun[2] / np.linalg.norm(sun))) == pytest.approx(declination, abs=0.02)


def test_earth_shadow():
    sun = np.array([g.AU_KM, 0.0, 0.0])
    positions = np.array([[7000.0, 0, 0], [-7000.0, 0, 0], [-7000.0, 7000.0, 0]])
    assert g.is_sunlit(positions, sun).tolist() == [True, False, True]
