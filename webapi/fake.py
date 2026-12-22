"""Test-only stand-ins for ANSYS (SIMLINK_FAKE_MAPDL=1): believable numbers, no licence, no VPN.

Templates are wrapped, never patched, so the real template code is untouched.
"""
from __future__ import annotations

import os
import struct
import tempfile
import time
import zlib

import numpy as np
from materialfit.ansys_export import COLS

from simlink import pictures
from simlink.references import kt_net_heywood


FAKE_TRUE = 1.2  # fake tensile: true stress 0.3 plastic strain past the neck, as a multiple of σ_u


def enabled() -> bool:
    return os.environ.get("SIMLINK_FAKE_MAPDL") == "1"


def _delay():
    time.sleep(float(os.environ.get("SIMLINK_FAKE_DELAY", "0.3")))


def _blank_png(path) -> None:
    """A white picture of the usual size, written without VTK."""
    w, h = pictures.SIZE

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress((b"\x00" + b"\xff" * 3 * w) * h)) + chunk(b"IEND", b""))


class FakeMapdl:
    def __init__(self):
        self.directory = tempfile.mkdtemp(prefix="simlink-fake-")

    def exit(self):
        pass


def fake_factory():
    _delay()
    return FakeMapdl()


class FakeSolve:
    """Delegates everything to the real template except solve()."""

    def __init__(self, template):
        self._t = template

    def __getattr__(self, name):
        return getattr(self._t, name)

    def solve(self, mapdl, p, mesh_level):
        _delay()
        if self._t.key == "plate":
            kt = kt_net_heywood(p["d"], p["W"]) * (1 + 0.002 * (1 - mesh_level))
            sigma_net = p["F"] / ((p["W"] - p["d"]) * p["t"])
            return {"sigma_max": kt * sigma_net, "sigma_net": sigma_net, "kt_net": kt,
                    "u_end": p["F"] * p["L"] / 2 / (p["E"] * p["W"] * p["t"]), "n_elem": 900 * 4 ** mesh_level}
        # a coarse mesh is a little too stiff: settles on the third mesh, like a real notch
        stiff = 1 + 0.03 / 4 ** mesh_level
        out = self._notched(p, stiff) if self._t.key == "notched" else self._tensile(p, stiff)
        out["n_elem"] = 900 * 4 ** mesh_level
        # local values settle slower than F_max: the plastic strain still moves after Çöz stops
        peak = out.get("uts_sim") or out["F_max"] / self._t._a0(p)
        out["seqv_max"] = 1.1 * peak * (1 + 0.05 / 2 ** mesh_level)
        out["epeq_max"] = 0.08 * (1 + 0.5 / 3 ** mesh_level)
        return out

    def save_pictures(self, mapdl, p, folder, index):
        """Real renderer on a made-up mesh, so the UI gets real PNGs without ANSYS. GitHub's machines
        (CI=true) have no GPU for VTK: there the pictures are blank."""
        ci = os.environ.get("CI") == "true"
        grid = pictures.synthetic_grid()
        layout = {"mirror": ("x", "y")} if self._t.key == "plate" else self._t.PICTURE_LAYOUT
        done = {}
        for kind in self._t.picture_kinds:
            name = f"case_{index:03d}_{kind}.png"
            if ci:
                _blank_png(folder / name)
            else:
                pictures.render(grid, grid.points[:, 0] * (1 + index), folder / name, pictures.LABELS[kind], **layout)
            done[kind] = name
        return done

    def _notched(self, p, stiff=1.0):
        """Hardening table → force on the notch section (×1.3 for the notch's constraint), past `pull`."""
        m = self._t.material
        ep, st = m.table[COLS[0]].to_numpy(float), m.table[COLS[1]].to_numpy(float)
        e = np.r_[0.0, np.expm1(ep + st / m.E)]
        s = np.r_[0.0, st / (1 + e[1:])]
        a = np.pi * p["d"] ** 2 / 4 * 1.3
        dl = e * p["Le"] * 0.25
        far = 3 if self._t.fracture and not self._t.fracture.find else 1.2
        dl = np.r_[dl[dl < p["pull"]], far * p["pull"]]
        f = np.interp(dl, e * p["Le"] * 0.25, s * a) * stiff
        out, _ = self._results(p, list(zip(dl.tolist(), f.tolist())), 0.6)
        return out

    def _results(self, p, curve, per_mm):
        """The real template's results on the fake curve; plastic strain grows with the elongation."""
        self._t._strains = [per_mm * dl for dl, _ in curve]
        self._t._spots = [(0.0, 0.0, 0.0)] * len(curve)
        return self._t._results(p, curve)

    def _tail_curve(self, e, s, k):
        """Post-peak test points × (tail stress at εp_u + 0.3) / (1.2 σ_u): the fake's 'true' tail passes 1.2 σ_u there."""
        from simlink import calibrate as cal
        m = self._t.material
        eu, su = cal.uts_point(m)
        ep = eu - su / m.E + 0.3
        have = float(np.interp(ep, m.table[COLS[0]], m.table[COLS[1]]))
        r = have / (FAKE_TRUE * su)
        s = np.r_[s[:k], s[k:] * (1 + 3 * (r - 1))]
        end = 1.1 * self._t.run_to
        return np.r_[e, end], np.r_[s, s[-1]]

    def _tensile(self, p, stiff=1.0):
        m = self._t.material
        if m.eng_strain is not None:
            e, s = np.asarray(m.eng_strain, float), np.asarray(m.eng_stress, float)
        else:  # from the hardening table: true -> engineering
            ep, st = m.table[COLS[0]].to_numpy(float), m.table[COLS[1]].to_numpy(float)
            e = np.expm1(ep + st / m.E)
            s = st / (1 + e)
            e, s = np.r_[0.0, e], np.r_[0.0, s]
        k = int(np.argmax(s)) + 1
        if self._t.run_to is not None:  # past the neck: the test's own curve, scaled by how far the tail is off
            e, s = self._tail_curve(e, s, k)
        else:
            e, s = np.r_[e[:k], e[k - 1] * 1.3], np.r_[s[:k], s[k - 1] * 0.9]  # neck: force drops
        a0 = self._t._a0(p)
        curve = [(float(x * p["L0"]), float(y * a0 * stiff)) for x, y in zip(e, s)]
        out, _ = self._results(p, curve, 3 / p["L0"])
        return out
