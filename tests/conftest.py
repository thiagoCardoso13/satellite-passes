import json

import pytest

from satpass.data import SNAPSHOT_DIR, parse


@pytest.fixture(scope="session")
def satellites():
    merged = {}
    for group in ("stations", "visual"):
        merged |= parse(json.loads((SNAPSHOT_DIR / f"{group}.json").read_text()))
    return merged
