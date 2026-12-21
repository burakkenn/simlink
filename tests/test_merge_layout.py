from pathlib import Path

import materialfit

ROOT = Path(__file__).resolve().parents[1]


def test_materialfit_imports_from_this_repo():
    assert (ROOT / "materialfit") in Path(materialfit.__file__).resolve().parents
