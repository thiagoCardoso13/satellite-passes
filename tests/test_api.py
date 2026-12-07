import json
from datetime import UTC, datetime

import httpx
import pytest
from fastapi.testclient import TestClient

from satpass.api import create_app
from satpass.data import SNAPSHOT_DIR, Catalogue

NOW = datetime(2026, 12, 7, tzinfo=UTC)
PLACE = {"norad_id": 25544, "lat": 38.2669, "lon": -0.6985}


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(Catalogue(tmp_path, offline=True), now=lambda: NOW))


def test_lists_satellites_with_data_age(client):
    listed = client.get("/api/satellites").json()
    iss = next(s for s in listed if s["norad_id"] == 25544)
    assert iss["name"] == "ISS (ZARYA)"
    assert 0 < iss["age_days"] < 1


def test_passes(client):
    body = client.get("/api/passes", params=PLACE).json()
    assert body["passes"][0]["rise"]["time"].startswith("2026-12-07T07:59")
    visible = client.get("/api/passes", params=PLACE | {"visible_only": True}).json()["passes"]
    assert visible and len(visible) < len(body["passes"])
    assert all(p["visible"] for p in visible)


def test_track(client):
    points = client.get("/api/track", params={"norad_id": 25544}).json()["points"]
    assert len(points) == 201
    assert all(abs(p["lat"]) <= 52 and 380 < p["altitude_km"] < 460 for p in points)


@pytest.mark.parametrize("change", [{"lat": 91}, {"lon": 181}, {"days": 11}, {"min_elevation": -1}])
def test_rejects_out_of_range_input(client, change):
    assert client.get("/api/passes", params=PLACE | change).status_code == 422


def test_unknown_satellite(client):
    assert client.get("/api/passes", params=PLACE | {"norad_id": 1}).status_code == 404


def test_page_is_served(client):
    assert "Satellite passes" in client.get("/").text


def mock_catalogue(tmp_path, handler):
    return Catalogue(tmp_path, client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_downloads_once_and_reuses_the_cache(tmp_path):
    calls = []

    def handler(request):
        calls.append(request.url.params["GROUP"])
        return httpx.Response(200, text=(SNAPSHOT_DIR / "stations.json").read_text())

    catalogue = mock_catalogue(tmp_path, handler)
    catalogue.satellites()
    catalogue.satellites()
    assert calls == ["stations", "visual"]
    assert json.loads((tmp_path / "stations.json").read_text())


@pytest.mark.parametrize("response", [httpx.Response(500), httpx.Response(200, text="Invalid query")])
def test_bad_download_falls_back_to_the_snapshot_without_retrying(tmp_path, response):
    calls = []

    def handler(request):
        calls.append(1)
        return response

    catalogue = mock_catalogue(tmp_path, handler)
    assert 25544 in catalogue.satellites()
    assert 25544 in catalogue.satellites()
    assert len(calls) == 4 and not list(tmp_path.glob("*.json"))


def test_uses_the_mirror_when_celestrak_does_not_answer(tmp_path):
    def handler(request):
        if request.url.host == "celestrak.org":
            raise httpx.ConnectTimeout("timed out")
        return httpx.Response(200, text=(SNAPSHOT_DIR / "stations.json").read_text())

    mock_catalogue(tmp_path, handler).satellites()
    assert sorted(p.name for p in tmp_path.glob("*.json")) == ["stations.json", "visual.json"]
