import sys
from pathlib import Path

import pytest


@pytest.mark.mapdl
def test_against_theory_in_ansys():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "validation"))
    import part_check
    assert part_check.main([]) == 0
