"""Test-only stand-ins for ANSYS (SIMLINK_FAKE_MAPDL=1): believable numbers, no licence, no VPN.

Templates are wrapped, never patched, so the real template code is untouched.
"""
from __future__ import annotations

import json
import os
import struct
import tempfile
import time
import zlib

import numpy as np
from materialfit.ansys_export import COLS

from simlink import pictures, scene3d
from simlink.part.beyond import COLLAPSE, Loading, State
from simlink.part.template import PartTemplate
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


def _fake_mesh(key, template, p):
    """(points, cells) of the modelled part: a plate quarter with its hole, a specimen's half section or eighth."""
    nx, ny = 8, 24
    s, t = np.meshgrid(np.linspace(0, 1, nx + 1), np.linspace(0, 1, ny + 1))
    if key == "plate":  # s: hole edge -> outer edge, t: angle 0..90°
        a, hx, hy = t * np.pi / 2, p["L"] / 2, p["W"] / 2
        with np.errstate(divide="ignore"):
            far = np.minimum(hx / np.abs(np.cos(a)), hy / np.abs(np.sin(a)))
        rho = p["d"] / 2 + s ** 2 * (far - p["d"] / 2)
        x, y = rho * np.cos(a), rho * np.sin(a)
        x[-1], y[0] = 0.0, 0.0
    else:
        length = p["Lc"] / 2 * 1.4
        y = t * length
        if key == "notched":
            half = np.vectorize(lambda v: template.radius_at(v, p))(y)
        else:
            width, grip = (p["W"], p["Wg"]) if key == "flat" else (p["D"], p["Dg"])
            half = np.interp(y, [0, p["Lc"] / 2, p["Lc"] / 2 * 1.15], [width / 2, width / 2, grip / 2])
        x = s * half
    points = np.c_[x.ravel(), y.ravel(), np.zeros(x.size)]
    n = np.arange((nx + 1) * (ny + 1)).reshape(ny + 1, nx + 1)
    quads = np.c_[n[:-1, :-1].ravel(), n[:-1, 1:].ravel(), n[1:, 1:].ravel(), n[1:, :-1].ravel()]
    if key != "flat":
        return points, {9: quads}
    upper = points + [0.0, 0.0, p["t"] / 2]
    return np.vstack([points, upper]), {12: np.c_[quads, quads + len(points)]}


class FakeSolve:
    """Delegates everything to the real template except solve()."""

    def __init__(self, template):
        self._t = template

    def __getattr__(self, name):
        return getattr(self._t, name)

    def solve(self, mapdl, p, mesh_level):
        out = self._solve(p, mesh_level)
        self._curve = out.get("curve")  # for save_scene
        return out

    def _solve(self, p, mesh_level):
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

    def save_scene(self, mapdl, p, folder, index):
        """A made-up mesh of the right shape, so the 3D view works without ANSYS (no VTK needed).
        The moments of a real export, each as long as the curve says there; the plate has no curve: one."""
        key = self._t.key
        if key == "plate":
            moments, curve = [(0, (1.0, 1.0))], None
            layout = {"shape": "plane", "mirror": ("x", "y"), "thickness": p["t"]}
        else:
            curve = self._curve
            top, end = max(f for _, f in curve) or 1.0, curve[-1][0] or 1.0
            chosen = scene3d.frame_sets([None] + list(range(1, len(curve))), curve)
            moments, layout = [(i, (curve[i][1] / top, curve[i][0] / end)) for i, _ in chosen], self._t.SCENE_LAYOUT
        points, cells = _fake_mesh(key, self._t, p)
        x, y = points[:, 0], points[:, 1]
        hot = 1 / (1 + np.hypot(x, y) / (np.hypot(x, y).max() / 4))  # highest at the middle / the hole

        def moment(state):
            load, pulled = state  # shares of the highest force and of the last elongation
            u = points * np.array([-0.02, 0.06, -0.02]) * pulled
            return u, {"vonmises": 500 * load * (0.3 + hot), "plastic": 0.2 * pulled * hot}

        name = scene3d.scene_name(index)
        scene3d.write(folder / name, points, cells, moments, moment, kinds=self._t.picture_kinds, curve=curve,
                      **layout)
        return name

    def _notched(self, p, stiff=1.0):
        """Hardening table → force on the notch section (×1.3 for the notch's constraint), past `pull`."""
        m = self._t.material
        ep, st = m.table[COLS[0]].to_numpy(float), m.table[COLS[1]].to_numpy(float)
        e = np.r_[0.0, np.expm1(ep + st / m.E)]
        s = np.r_[0.0, st / (1 + e[1:])]
        a = np.pi * p["d"] ** 2 / 4 * 1.3
        dl = e * p["Le"] * 0.25
        far, pull = 3 if self._t.fracture and not self._t.fracture.find else 1.2, self._t._pull(p)
        dl = np.r_[dl[dl < pull], far * pull]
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


class FakePart(PartTemplate):
    """A real mesh with made-up stresses: they fall away from the loaded faces and grow with the load."""
    first_size, curvature = 1 / 12, 12  # coarse: nothing is learned from a finer one, and the tests wait for it

    def _ansys(self, m, mesh, force):
        _delay()
        held = self._middle(self.setup.fixed)
        loaded = self._middle([q.face for q in self.setup.loads] or [f.id for f in self.part.faces])  # none: only its own weight
        d, total = self.part.diagonal, force.sum(axis=0)
        push = float(np.abs(force).sum())
        vm = push * 0.2 / (0.2 + np.linalg.norm(mesh.xyz - (held + loaded) / 2, axis=1) / d) / self.part.area * 40
        far = np.linalg.norm(mesh.xyz - held, axis=1) / d
        u = np.outer(far ** 2, total / (np.linalg.norm(total) or 1)) * push * d / (self.setup.material.E * self.part.area) * 300
        return (vm[mesh.own.node] if self.part.many else vm), u, -total

    def _middle(self, faces) -> np.ndarray:
        """Of the faces themselves: the mean of their nodes would move with every mesh that is finer at one side, and the stresses with it."""
        of = [self.part.face(i) for i in faces]
        return np.average([f.center for f in of], axis=0, weights=[f.area for f in of])

    def _buckle_load(self, m, mesh, top):
        """Euler's, of the box around a long thin part that is pressed along its length; the others never buckle."""
        size = np.array(self.part.size)
        thin, wide, long = np.sort(size)
        q, axis = next(iter(self.setup.loads), None), "XYZ"[int(size.argmax())]
        if long < 15 * thin or q is None or q.dir != axis or q.unit != "N":
            return None
        held = mesh.xyz[np.unique(mesh.faces[self.setup.fixed[0]])].mean(axis=0)
        if (held - mesh.xyz.mean(axis=0))["XYZ".index(axis)] * q.sign < 0:  # pulled
            return None
        v = float(np.pi ** 2 * self.setup.material.E * wide * thin ** 3 / 12 / (2 * long) ** 2 / q.value)
        return v if v <= top else None

    def directions(self, m, mesh, forces):
        """Z as _ansys has it; X and Y are easier on the part, each in a component of its own."""
        _delay()
        self.stop()
        stress, moved = np.zeros((len(forces), len(mesh.xyz), 6)), np.zeros((len(forces), len(mesh.xyz), 3))
        for k, force in enumerate(forces):
            for i, share in enumerate((0.3, 0.6, 1.0)):
                part = np.outer(force[:, i], np.eye(3)[i])
                if abs(part.sum()) > 1e-6 * np.abs(force).sum():  # those of a pin that only press the hole apart do nothing here
                    vm, u, _ = FakePart._ansys(self, m, mesh, part)
                    way = np.sign(part.sum())
                    stress[k, :, 3 + i] = way * share * vm / 3 ** 0.5
                    moved[k] += share * u
        return stress, moved

    def plastic(self, m, mesh, force, curve, strain, watched, u0, end, tell):
        vm, u, _ = self._ansys(m, mesh, force)
        sy = self.setup.material.sy
        carried = 2 * sy / vm.max()  # of the load
        shares = [min(1.0, carried) * k / 4 for k in range(1, 5)]
        states = [State(q, u * q * (1 + q / 2), np.minimum(vm * q, sy), np.maximum(vm * q - sy, 0) / self.setup.material.E * 3) for q in shares]
        last = states[-1]
        if carried < 1:
            return Loading(states, None, carried, True, COLLAPSE)
        tell("release")
        left = State(0.0, last.u / 5, last.vm / 2, last.ep)
        self.stop()
        if end is None:
            return Loading(states, left, 1.0, False)
        tell("limit")
        _delay()
        self.stop()
        return Loading(states, left, carried if carried <= 4 else None, True, COLLAPSE if carried <= 4 else None)


class FakeChatGPT:
    """Signs in at once and answers by a word in the question, so that the page can be tried without an account."""

    def __init__(self):
        self.signed, self.said = False, None

    def state(self) -> dict:
        return {"signed": self.signed, "email": "test@example.com" if self.signed else "", "waiting": False, "link": None, "failed": None}

    def begin(self) -> str:
        self.signed = True
        return "about:blank"

    def cancel(self) -> None:
        pass

    def logout(self) -> None:
        self.signed = False

    def ask(self, rules: str, said: str, schema: dict, still=None) -> str:
        _delay()
        self.said = json.loads(said)
        q, facts = self.said["question"].lower(), self.said["screen"].get("facts", [])
        card = {}
        if "hafif" in q:
            text, card = "Tamam, parca hafiflesin.", {"kind": "plan", "goal": "light", "least": 1.5, "keep": ["hole"]}
        elif "kilo" in q:
            text, card = "200 kilo asagi ceker.", {"kind": "load", "value": 200, "unit": "kg", "dir": "Z", "sign": -1}
        elif "malzeme" in q:
            text, card = "Ti-6Al-4V dene.", {"kind": "material", "material": "Ti-6Al-4V"}
        elif "bozuk" in q:
            return "bu JSON degil"
        else:
            text = "Sonuc:\n\n" + " ve ".join("{{%s}}" % f["id"] for f in facts if f["ansys"]) + " {{yok}}"
        return json.dumps({"text": text, "card": card, "asks": ["Peki ya sonra?"]})
