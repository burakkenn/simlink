import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def pytest_collection_modifyitems(config, items):
    if os.environ.get("SIMLINK_MAPDL") == "1":
        return
    skip = pytest.mark.skip(reason="MAPDL testi: SIMLINK_MAPDL=1 ve İTÜ VPN gerekli")
    for item in items:
        if "mapdl" in item.keywords:
            item.add_marker(skip)
