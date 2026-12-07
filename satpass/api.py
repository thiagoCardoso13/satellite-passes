"""HTTP API and the static web page."""

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated

import numpy as np
from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles

from satpass import geometry as g
from satpass.data import Catalogue, Satellite
from satpass.passes import Pass, Point, find_passes

WEB_DIR = Path(__file__).resolve().parent / "web"

Latitude = Annotated[float, Query(ge=-90, le=90)]
Longitude = Annotated[float, Query(ge=-180, le=180)]


def _point(point: Point) -> dict:
    return {
        "time": point.time.isoformat(timespec="seconds"),
        "azimuth": round(point.azimuth, 1),
        "elevation": round(point.elevation, 1),
        "range_km": round(point.range_km),
        "sunlit": point.sunlit,
    }


def _pass(found: Pass) -> dict:
    return {
        "rise": _point(found.rise),
        "culmination": _point(found.culmination),
        "set": _point(found.set),
        "visible": found.visible,
        "track": [_point(p) for p in found.track],
    }


def create_app(catalogue: Catalogue | None = None, now=lambda: datetime.now(UTC)) -> FastAPI:
    if catalogue is None:
        catalogue = Catalogue(
            Path(os.environ.get("SATPASS_CACHE", ".cache")), offline=bool(os.environ.get("SATPASS_OFFLINE"))
        )
    app = FastAPI(title="Satellite passes", version="0.1.0")

    def find(norad_id: int) -> Satellite:
        satellite = catalogue.satellites().get(norad_id)
        if satellite is None:
            raise HTTPException(404, "unknown satellite")
        return satellite

    def describe(satellite: Satellite) -> dict:
        return {
            "norad_id": satellite.norad_id,
            "name": satellite.name,
            "epoch": satellite.epoch.isoformat(timespec="seconds"),
            "age_days": round((now() - satellite.epoch).total_seconds() / 86400, 2),
        }

    @app.get("/healthz")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/satellites")
    def satellites() -> list[dict]:
        return sorted((describe(s) for s in catalogue.satellites().values()), key=lambda s: s["name"])

    @app.get("/api/passes")
    def passes(
        norad_id: int,
        lat: Latitude,
        lon: Longitude,
        alt: Annotated[float, Query(ge=-500, le=9000)] = 0,
        days: Annotated[float, Query(gt=0, le=10)] = 5,
        min_elevation: Annotated[float, Query(ge=0, le=80)] = 10,
        visible_only: bool = False,
    ) -> dict:
        satellite = find(norad_id)
        start = now()
        found = find_passes(
            satellite.satrec, g.Observer(lat, lon, alt), start, start + timedelta(days=days), min_elevation
        )
        return {
            "satellite": describe(satellite),
            "passes": [_pass(p) for p in found if p.visible or not visible_only],
        }

    @app.get("/api/track")
    def track(norad_id: int, minutes: Annotated[int, Query(ge=10, le=200)] = 100) -> dict:
        satellite = find(norad_id)
        start = now()
        offsets = np.arange(0, minutes * 60 + 1, 30)
        jd = g.julian(start) + offsets / 86400
        lat, lon, altitude = g.ground_point(g.teme_to_ecef(g.propagate(satellite.satrec, jd), jd))
        return {
            "satellite": describe(satellite),
            "points": [
                {
                    "time": (start + timedelta(seconds=int(s))).isoformat(timespec="seconds"),
                    "lat": round(float(a), 3),
                    "lon": round(float(o), 3),
                    "altitude_km": round(float(h)),
                }
                for s, a, o, h in zip(offsets, lat, lon, altitude, strict=True)
                if np.isfinite(a)
            ],
        }

    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
    return app
