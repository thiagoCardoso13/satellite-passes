"""Orbital elements from CelesTrak (OMM JSON), cached so the source is not hammered."""

import json
import logging
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx
from sgp4 import omm
from sgp4.api import Satrec

URL = "https://celestrak.org/NORAD/elements/gp.php"
# CelesTrak does not answer some cloud hosts; a scheduled workflow keeps a copy on the `data` branch.
MIRROR = "https://raw.githubusercontent.com/thiagoCardoso13/satellite-passes/data"
GROUPS = ("stations", "visual")
MIN_REFRESH_SECONDS = 2 * 3600  # CelesTrak updates GP data every two hours
SNAPSHOT_DIR = Path(__file__).parent / "snapshot"

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Satellite:
    norad_id: int
    name: str
    epoch: datetime
    satrec: Satrec


def parse(records: list[dict]) -> dict[int, Satellite]:
    satellites = {}
    for record in records:
        satrec = Satrec()
        omm.initialize(satrec, record)
        norad_id = int(record["NORAD_CAT_ID"])
        epoch = datetime.fromisoformat(record["EPOCH"]).replace(tzinfo=UTC)
        satellites[norad_id] = Satellite(norad_id, record["OBJECT_NAME"], epoch, satrec)
    return satellites


class Catalogue:
    """Serves cached elements and refreshes them when old; a failed download keeps the old copy."""

    def __init__(self, cache_dir: Path, offline: bool = False, client: httpx.Client | None = None):
        self.cache_dir = cache_dir
        self.offline = offline
        self.client = client or httpx.Client(
            timeout=httpx.Timeout(15, connect=5), headers={"User-Agent": "satpass/0.1"}
        )
        self._attempted: dict[str, float] = {}

    def _fetch(self, url: str, params: dict | None = None) -> str | None:
        try:
            response = self.client.get(url, params=params)
            response.raise_for_status()
            parse(response.json())  # never replace a good copy with an unreadable one
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
            log.warning("could not download %s: %s", url, error)
            return None
        return response.text

    def _download(self, group: str, path: Path) -> None:
        now = time.time()
        if now - self._attempted.get(group, 0) < MIN_REFRESH_SECONDS:
            return
        self._attempted[group] = now
        text = self._fetch(URL, {"GROUP": group, "FORMAT": "json"}) or self._fetch(f"{MIRROR}/{group}.json")
        if text is None:
            return
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(text)
        temporary.replace(path)

    def _records(self, group: str) -> list[dict]:
        path = self.cache_dir / f"{group}.json"
        stale = not path.exists() or time.time() - path.stat().st_mtime >= MIN_REFRESH_SECONDS
        if stale and not self.offline:
            self._download(group, path)
        source = path if path.exists() else SNAPSHOT_DIR / f"{group}.json"
        return json.loads(source.read_text())

    def satellites(self) -> dict[int, Satellite]:
        merged: dict[int, Satellite] = {}
        for group in GROUPS:
            merged.update(parse(self._records(group)))
        return merged
