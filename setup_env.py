"""Point this venv at the sibling MaterialFit package (read-only, no install).

MaterialFit is not pip-installable as-is and its code must not be changed,
so a .pth file adds its folder to sys.path.
"""
import site
import sys
from pathlib import Path

mf = Path(__file__).resolve().parent.parent / "materialfit"
if not (mf / "materialfit" / "__init__.py").exists():
    sys.exit(f"MaterialFit bulunamadı: {mf}")
target = Path(site.getsitepackages()[-1]) / "materialfit_path.pth"
target.write_text(str(mf) + "\n", encoding="utf-8")
print("yazıldı:", target)
