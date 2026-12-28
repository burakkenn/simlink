"""Unload–reload loops: detection, envelope, modulus from the unloading branches."""
import numpy as np
import pandas as pd
import pytest

from materialfit.io import to_engineering
from materialfit.loops import envelope_mask, find_loops, unload_modulus
from materialfit.pipeline import analyze

E = 110_000.0


def flow(eps):
    """Soft copper-like monotonic curve: yields early, hardens a lot."""
    return np.minimum(E * eps, 40 + 900 * np.maximum(eps, 0) ** 0.6)


def looped(at=(0.01, 0.02, 0.03), to=0.0, end=0.05, noise=0.2, seed=0):
    """Strain/stress with unloading to `to`·σ at each strain in `at`, then reloading."""
    rng = np.random.default_rng(seed)
    s, t = [], []
    marks = list(at) + [end]
    e0 = 0.0
    for e1 in marks:
        e = np.linspace(e0, e1, 400)
        s.append(e)
        t.append(flow(e))
        if e1 != end:
            top = flow(e1)
            low = to * top
            soft = E / (1 + e1) ** 2  # E of the metal, seen in engineering values at this stretch
            back = e1 - (top - low) / soft
            down = np.linspace(e1, back, 60)[1:]
            s += [down, down[::-1]]
            t += [top - soft * (e1 - down), (top - soft * (e1 - down))[::-1]]
        e0 = e1
    s, t = np.concatenate(s), np.concatenate(t)
    return s, t + rng.normal(0, noise, len(t))


def test_finds_every_loop():
    s, t = looped()
    loops = find_loops(s, t)
    assert len(loops) == 3
    assert [round(s[lp.start], 3) for lp in loops] == [0.01, 0.02, 0.03]


def test_partial_unloading_is_a_loop():
    s, t = looped(to=0.5)
    assert len(find_loops(s, t)) == 3


def test_envelope_has_no_big_drop():
    s, t = looped()
    keep = envelope_mask(len(t), find_loops(s, t))
    te = t[keep]
    assert np.all(np.diff(te) > -3.0)
    assert keep.sum() < len(t) - 300


def test_unload_modulus():
    s, t = looped()
    assert unload_modulus(s, t, find_loops(s, t)) == pytest.approx(E, rel=0.02)


def test_unload_modulus_of_a_long_stretched_specimen():
    """At 15 % the engineering slope is a quarter below E."""
    s, t = looped(at=(0.15,), end=0.2)
    assert unload_modulus(s, t, find_loops(s, t)) == pytest.approx(E, rel=0.02)


def test_loop_on_a_yield_plateau():
    """The upper yield stays the highest stress for long; the unloading starts below it, on the plateau."""
    up = np.linspace(0, 0.0019, 60)
    plateau, on = np.linspace(0.002, 0.015, 200), np.linspace(0.015, 0.06, 500)
    down = np.linspace(0.015, 0.015 - 340 / 200e3, 60)[1:]
    s = np.concatenate([up, plateau, down, down[::-1], on])
    t = np.concatenate([200e3 * up, np.full(200, 340.0), 340 - 200e3 * (0.015 - down), (340 - 200e3 * (0.015 - down))[::-1],
                        340 + 2500 * (on - 0.015)])
    loops = find_loops(s, t)
    assert len(loops) == 1 and s[loops[0].start] == pytest.approx(0.015) and abs(t[loops[0].bottom]) < 1
    assert t[envelope_mask(len(t), loops)][100:].min() > 330
    assert unload_modulus(s, t, loops) == pytest.approx(200e3 * 1.015 ** 2, rel=0.001)  # 200 GPa was the engineering slope


def test_clean_curve_has_no_loops():
    s = np.linspace(0, 0.05, 1500)
    assert find_loops(s, flow(s)) == []


def test_fracture_drop_is_not_a_loop():
    s = np.linspace(0, 0.05, 1500)
    t = flow(s)
    t[-50:] = 1.0  # broke
    assert find_loops(s, t) == []


def test_relaxation_pause_is_not_a_loop():
    """Stress relaxes while the strain is held: no strain comes back, so it is not unloading."""
    s1 = np.linspace(0, 0.02, 600)
    hold = np.full(200, 0.02)
    s2 = np.linspace(0.02, 0.04, 600)
    top = flow(0.02)
    relax = top * (1 - 0.35 * np.linspace(0, 1, 200))
    s = np.concatenate([s1, hold, s2])
    t = np.concatenate([flow(s1), relax, np.maximum(flow(s2), relax[-1] + np.linspace(0, 1, 600))])
    assert find_loops(s, t) == []


def _df(s, t):
    return pd.DataFrame({"Strain (mm/mm)": s, "Stress (MPa)": t})


def test_curve_keeps_only_the_envelope_and_the_unload_E():
    s, t = looped()
    c = to_engineering(_df(s, t), "stress_strain", "Strain (mm/mm)", "Stress (MPa)")
    assert c.unload_E == pytest.approx(E, rel=0.02)
    assert np.all(np.diff(c.stress) > -3.0)
    assert any("3 boşaltma" in str(w) for w in c.warnings)


def test_analysis_uses_the_unload_E():
    s, t = looped()
    c = to_engineering(_df(s, t), "stress_strain", "Strain (mm/mm)", "Stress (MPa)")
    a = analyze(c)
    assert a.elastic.E == pytest.approx(E, rel=0.02)
    assert any("boşaltma" in str(w) for w in a.elastic.warnings)
    assert a.yld is not None  # not "brittle"
    # 0.2 % offset on the true monotonic curve
    eps = np.linspace(0, 0.05, 200001)
    rp = flow(eps)[np.argmax(flow(eps) - E * (eps - 0.002) < 0)]
    assert a.yld.rp02 == pytest.approx(rp, rel=0.03)
    assert a.props.uts == pytest.approx(flow(0.05), rel=0.01)


def test_manual_range_uses_the_loading_slope():
    s, t = looped()
    c = to_engineering(_df(s, t), "stress_strain", "Strain (mm/mm)", "Stress (MPa)")
    a = analyze(c, stress_range=(5.0, 30.0))
    assert a.elastic.stress_range == (5.0, 30.0)
    assert not any("boşaltma" in str(w) for w in a.elastic.warnings)


def test_api_auto_range_follows_the_unload_E_line(tmp_path):
    from material.test_api_analyze import make_client
    c = make_client(tmp_path)
    s, t = looped()
    csv = _df(s, t).to_csv(sep=";", index=False)
    j = c.post("/api/mat/load", files={"file": ("cu.csv", csv.encode("utf-8"))}).json()
    req = {"file_id": j["file_id"], "mode": "stress_strain", "x_col": "Strain (mm/mm)", "y_col": "Stress (MPa)"}
    auto = c.post("/api/mat/analyze", json=req).json()
    manual = c.post("/api/mat/analyze", json={**req, "range": [5.0, 30.0]}).json()
    assert auto["results"]["E"] == pytest.approx(E, rel=0.02)
    assert manual["auto_range"] == auto["auto_range"]
