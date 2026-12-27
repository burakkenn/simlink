import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # parts.py

# Test modules import webapi.main at collection time, and that builds the module-level app: it must
# already see a throw-away LOCALAPPDATA, never the user's real SimLink / MaterialFit folders.
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="simlink-test-localappdata-")


def pytest_collection_modifyitems(config, items):
    if os.environ.get("CI") == "true":  # GitHub sets it
        no_gpu = pytest.mark.skip(reason="VTK çizimi: GitHub'ın Windows makinesinde GPU yok; yerelde çalışır")
        for item in items:
            if "renders" in item.keywords:
                item.add_marker(no_gpu)
    if os.environ.get("SIMLINK_MAPDL") == "1":
        return
    skip = pytest.mark.skip(reason="MAPDL testi: SIMLINK_MAPDL=1 ve İTÜ VPN gerekli")
    for item in items:
        if "mapdl" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(autouse=True)
def _no_real_local_appdata(tmp_path_factory, monkeypatch):
    """Never read or write the user's real SimLink / MaterialFit folders (settings, uploaded files)."""
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path_factory.mktemp("localappdata")))


@pytest.fixture(autouse=True)
def _no_real_folder_records(tmp_path_factory, monkeypatch):
    """Tests never see (or remove) the ANSYS folders of a real run on this computer."""
    from simlink import cleanup
    monkeypatch.setattr(cleanup, "RECORDS", tmp_path_factory.mktemp("records") / "folders", raising=False)
