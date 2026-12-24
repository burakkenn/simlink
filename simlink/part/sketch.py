"""The old and the new part cut through, with the sizes that change, for web/src/part/Sketch.svelte. mm, in the plane of the cut."""
from __future__ import annotations

import math

import numpy as np


def view_of(changes, part) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(look, u, v): the direction that shows the most changes, right and up on the drawing."""
    axes = [np.eye(3)[1], np.eye(3)[0], np.eye(3)[2]]  # from the side first
    round_ones = [np.array(c.axis) for c in changes if c.what not in ("wall", "extent")]

    def shows(d) -> tuple[int, float, float]:
        n = sum(abs(np.array(c.axis) @ d) < 0.05 if c.what in ("wall", "extent") else abs(np.array(c.axis) @ d) > 0.95 for c in changes)
        across = [s for s, a in zip(part.size, np.abs(d)) if a < 0.5]
        if len(across) < 2:
            return n, 0.0, 0.0
        large = min((c.old / max(across) for c in changes if c.what == "extent"), default=1.0)  # its size fills the drawing
        return n, round(large, 3), float(np.prod(across))

    look = max(axes + round_ones, key=shows)
    k = int(np.abs(look).argmax())
    if look[k] * (1 if k == 1 else -1) < 0:
        look = -look
    v = np.eye(3)[1 if k == 2 else 2]
    v = v - (v @ look) * look
    v = v / np.linalg.norm(v)
    return look, np.cross(look, v), v


def _text(v: float) -> float:
    return round(v, 2)


def _crossings(loops, along: int, at: float) -> list[float]:
    """Where a line at `at` across `along` (0: a level line, 1: an upright one, by which coordinate it runs) meets the outlines."""
    out = []
    for w in loops:
        p = np.asarray(w, float)
        a, b = p[:-1], p[1:]
        s, e = a[:, 1 - along] - at, b[:, 1 - along] - at
        hit = (s < 0) != (e < 0)
        out += (a[hit, along] + (b[hit, along] - a[hit, along]) * (s[hit] / (s[hit] - e[hit]))).tolist()
    return sorted(out)


def _arc(part, face: int, u, v) -> tuple[np.ndarray, np.ndarray, float, float]:
    """The middle of a rounding, the way from there to the middle of its circle, both in the plane, its radius,
    and how far the sharp corner was from that middle."""
    f = part.face(face)
    p = np.asarray(part.points, float)[np.asarray(part.tris, int)[np.asarray(part.tri_face) == face]]
    cross = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    total = cross.sum(axis=0) / np.linalg.norm(cross, axis=1).sum()
    share = np.linalg.norm(total)
    d = total / max(share, 1e-12)
    at = np.array(f.center) - d * f.dims[0] * (1 - share)
    flat = np.array([d @ u, d @ v])
    a, b = 1e-3, 1.5  # half of its angle: the mean normal of an arc is sin(w)/w long
    for _ in range(40):
        w = (a + b) / 2
        a, b = (w, b) if math.sin(w) / w > share else (a, w)
    return np.array([at @ u, at @ v]), flat / max(np.linalg.norm(flat), 1e-12), f.dims[0], f.dims[0] * (1 / math.cos(a) - 1)


def sketch(changes, old, new, made: dict[str, str], hot, cut: dict, look, u, v) -> dict:
    flat = np.concatenate([np.asarray(w, float) for w in [*cut["old"], *cut["new"]]])
    low, high = flat.min(axis=0), flat.max(axis=0)
    size = float((high - low).max())
    ref = np.clip([hot @ u, hot @ v], low, high)
    dims: list[list[dict]] = [[], []]
    marks, whole = [ref], False

    def place(p, a):
        return float(np.array(p) @ a)

    for c in changes:
        n = np.array(c.axis)
        if c.what in ("wall", "extent"):
            if abs(n @ look) > 0.05:
                continue
            k = 0 if abs(n @ u) > 0.99 else 1 if abs(n @ v) > 0.99 else None
            if k is None:
                continue
            axis = (u, v)[k]
            spans = [sorted((place(q.face(c.face).center, axis), place(q.face(c.other).center, axis))) for q in (old, new)]
            texts = [_text(c.old), _text(c.new)]
            if c.what == "extent":
                whole = True
                at = float(low[1] - 0.1 * size) if k == 0 else float(high[0] + 0.1 * size)
                for side, (a, b), t in zip(dims, spans, texts):
                    side.append({"kind": "len" if k == 0 else "wide", "at": at, "a": a, "b": b, "size": t})
                continue
            room, best = 1e-3 * size, None
            for at in np.linspace(low[1 - k], high[1 - k], 83)[1:-1]:
                fits = True
                for loops, (a, b) in zip((cut["old"], cut["new"]), spans):
                    x = _crossings(loops, k, float(at))
                    fits &= any(abs(p - a) < room and abs(q - b) < room for p, q in zip(x[::2], x[1::2]))
                if fits and (best is None or abs(abs(at - ref[1 - k]) - 0.4 * size) < abs(abs(best - ref[1 - k]) - 0.4 * size)):
                    best = float(at)
            if best is None:
                continue
            for side, (a, b), t in zip(dims, spans, texts):
                side.append({"kind": "h" if k == 0 else "v", "at": best, "a": a, "b": b, "size": t})
            marks += [np.array([q, best] if k == 0 else [best, q]) for q in spans[1]]
        elif abs(n @ look) < 0.95:
            continue
        elif c.what in ("round", "edge"):
            name = next((int(i) for i, key in made.items() if key in c.keys and new.face(int(i)) and new.face(int(i)).kind == "inner"), None)
            after = new.face(c.face) if c.what == "round" else new.face(name) if name else None
            if after is None:
                continue
            q, d, _, off = _arc(new, after.id, u, v)
            corner = q - d * off if c.what == "edge" else None
            p, e = _arc(old, c.face, u, v)[:2] if c.what == "round" else (corner, d)
            for side, at, way, t in ((dims[0], p, e, c.old), (dims[1], q, d, c.new)):
                side.append({"kind": "r", "x": float(at[0]), "y": float(at[1]), "dx": _way(way[0]), "dy": _way(way[1]), "size": _text(t), "round": True})
            marks += [p, q]
        else:
            mid = np.array([place(old.face(c.face).center, u), place(old.face(c.face).center, v)])
            for side, t in zip(dims, (c.old, c.new)):
                rim = mid + t / 2 * 0.5 ** 0.5
                side.append({"kind": "r", "x": float(rim[0]), "y": float(rim[1]), "dx": 1, "dy": 1, "size": _text(t), "round": False})
            marks += [mid - c.old, mid + c.old]
    pad = 0.17 * size
    a, b = (low, high) if whole else (np.maximum(np.min(marks, axis=0), low), np.minimum(np.max(marks, axis=0), high))
    far = {"hole": 5, "shaft": 5, "wall": 12}
    near = [max(far[c.what] * c.old for c in changes)] if all(c.what in far for c in changes) else []
    if near:
        pad = min(pad, 0.4 * near[0])
    room = np.maximum(min([0.62 * size, *near]) - (b - a) - 2 * pad, 0)
    if not whole:  # a part of it, as large as the smallest change can still be seen on; the edge of the part is used up first
        a, b = a - room / 2, b + room / 2
        for k in range(2):
            move = max(low[k] - a[k], 0) - max(b[k] - high[k], 0)
            a[k], b[k] = a[k] + move, b[k] + move
    wide = any(q["kind"] == "wide" for q in dims[0])
    below = any(q["kind"] == "len" for q in dims[0])
    a, b = a - [pad, (0.36 if wide else 0.3) * size if below else pad], b + [0.74 * size if wide else pad, pad]
    span = b - a
    least = 0.62 * float(span.max())  # not a thin strip
    grow = np.maximum(least - span, 0) / 2
    a, b = a - grow, b + grow
    for q in dims[0] + dims[1]:  # its text stands to the right of it (web/src/part/Sketch.svelte: a drawing is 168 wide)
        if q["kind"] == "h":
            one = float(b[0] - a[0]) / 168
            move = max(0.0, min(q["b"] + 90 * one - float(b[0]), min(d["a"] for d in dims[0] + dims[1] if d["kind"] == "h") - 30 * one - float(a[0])))
            a[0], b[0] = a[0] + move, b[0] + move
    box = [float(a[0]), float(a[1]), float(b[0] - a[0]), float(b[1] - a[1])]
    names = {k: [[[round(x, 3), round(y, 3)] for x, y in w] for w in cut.get(k, [])] for k in ("old", "new", "plus", "minus")}
    return {**names, "dims": [[_short(q) for q in side] for side in dims], "box": [round(q, 3) for q in box], "from": "top" if abs(look[2]) > 0.9 else "side"}


def _way(v: float) -> int:
    return 1 if v >= 0 else -1


def _short(q: dict) -> dict:
    return {k: round(x, 3) if isinstance(x, float) and math.isfinite(x) else x for k, x in q.items()}
