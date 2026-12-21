import pandas as pd
import pytest

from materialfit.io import to_engineering
from materialfit.pipeline import analyze
from material.synthetic import make_curve, rp02_true_value


def _curve(**kw):
    s, t = make_curve(**kw)
    return to_engineering(pd.DataFrame({"e": s, "s": t}), "stress_strain", "e", "s")


def test_analyze_end_to_end():
    a = analyze(_curve())
    assert a.elastic.E == pytest.approx(200_000, rel=0.01)
    assert a.yld.rp02 == pytest.approx(rp02_true_value(200_000, 300, 600, 0.4), rel=0.02)
    assert a.ludwik.params["n"] == pytest.approx(0.4, rel=0.05)
    assert len(a.table) > 5
    assert [w for w in a.warnings if "tahmin" not in w] == []


def test_analyze_manual_range_used():
    a = analyze(_curve(), stress_range=(50.0, 150.0))
    assert a.elastic.stress_range == (50.0, 150.0)


def test_analyze_collects_curve_warnings():
    a = analyze(_curve(after_fracture=True))
    assert any("Kopma" in w for w in a.warnings)


def _luders_curve():
    import numpy as np
    E = 200_000.0
    e1 = np.linspace(0, 320 / E, 60)
    e2 = np.linspace(e1[-1] + 1e-5, e1[-1] + 0.0003, 10)
    e3 = np.linspace(e2[-1] + 1e-4, 0.02, 120)
    e4 = np.linspace(0.0201, 0.15, 400)
    strain = np.concatenate([e1, e2, e3, e4])
    stress = np.concatenate([E * e1, np.linspace(318, 280, 10), np.full(120, 280.0),
                             280 + 700 * (e4 - 0.02) ** 0.45])
    return strain, stress


def test_luders_table_follows_plateau_not_upper_yield():
    import numpy as np
    s, t = _luders_curve()
    a = analyze(to_engineering(pd.DataFrame({"e": s, "s": t}), "stress_strain", "e", "s"))
    assert a.yld.upper_yield == pytest.approx(320, abs=1)
    assert a.yld.luders_end_strain == pytest.approx(0.02, abs=0.002)
    tab = a.table.iloc[:, :2].to_numpy(float)
    assert tab[0, 1] == pytest.approx(280, abs=2)
    # inside the plateau: true stress ~ 280 * (1 + eps) ~ 283 MPa, not the 320 MPa upper yield
    assert np.interp(0.01, tab[:, 0], tab[:, 1]) == pytest.approx(283.0, rel=0.02)
    assert a.eps_p.min() == 0.0 and a.sigma_p[0] == pytest.approx(280, abs=2)


def test_luders_fit_excludes_plateau():
    s, t = _luders_curve()
    a = analyze(to_engineering(pd.DataFrame({"e": s, "s": t}), "stress_strain", "e", "s"))
    assert a.ludwik.params["n"] == pytest.approx(0.45, abs=0.08)


def _tab(a):
    return a.table.iloc[:, :2].to_numpy(float), a.table["Kaynak"].tolist()


def test_default_extension_reaches_large_strain():
    import numpy as np
    a = analyze(_curve())
    assert a.extrap is not None
    assert a.extrap.alpha == 0.5 and a.extrap.alpha_source == "varsayılan"
    assert any("tahmin" in w for w in a.warnings)
    tab, src = _tab(a)
    assert tab[-1, 0] >= 1.0
    assert np.all(np.diff(tab[:, 0]) > 0) and np.all(np.diff(tab[:, 1]) > 0)
    assert 0 < src.count("tahmin") <= 10
    assert src[0] == "akma başlangıcı" and src[1] == "deneyden"


def test_csv_and_apdl_stay_two_columns():
    from materialfit.ansys_export import apdl_snippet, workbench_csv
    a = analyze(_curve())
    lines = workbench_csv(a.table).splitlines()
    assert lines[0] == "Plastic Strain [-],Stress [MPa]"
    assert lines[1].count(",") == 1
    assert "Kaynak" not in apdl_snippet(200000.0, 0.3, a.table)


def test_reduction_area_sets_alpha():
    a = analyze(_curve(), reduction_area=0.6)
    assert a.extrap.alpha_source == "Z"
    assert a.extrap.fracture is not None
    tab, _ = _tab(a)
    assert tab[-1, 0] >= a.extrap.fracture[0] - 1e-9


def test_user_alpha_and_invalid_z():
    a = analyze(_curve(), alpha=1.0)
    assert a.extrap.alpha == 1.0 and a.extrap.alpha_source == "kullanıcı"
    b = analyze(_curve(), reduction_area=0.01)  # eps_f < uniform strain -> ignored
    assert b.extrap.alpha_source == "varsayılan"
    assert any("Z" in w and "kullanılmadı" in w for w in b.warnings)


def test_luders_extension_continuous():
    s, t = _luders_curve()
    a = analyze(to_engineering(pd.DataFrame({"e": s, "s": t}), "stress_strain", "e", "s"))
    tab, src = _tab(a)
    i = src.index("tahmin")
    assert tab[i, 1] >= tab[i - 1, 1]


def test_no_extension_when_fits_fail():
    import numpy as np
    E = 200_000.0
    e1 = np.linspace(0, 0.002, 100)
    e2 = np.array([0.0026, 0.0034, 0.0042, 0.0050, 0.0060])
    strain = np.concatenate([e1, e2, [0.0065]])
    stress = np.concatenate([E * e1, [420.0, 432.0, 440.0, 445.0, 447.0], [10.0]])
    a = analyze(to_engineering(pd.DataFrame({"e": strain, "s": stress}), "stress_strain", "e", "s"))
    assert a.extrap is None
    assert any("uzatılamadı" in w for w in a.warnings)


def _voce_saturating_curve():
    import numpy as np
    E = 200_000.0
    ep = np.linspace(0, 0.25, 600)
    st = 800 + 300 * (1 - np.exp(-60 * ep))
    et = ep + st / E
    el = np.linspace(0, 800 / E, 80)[:-1]
    eng_e = np.concatenate([el, np.expm1(et)])
    eng_s = np.concatenate([E * el, st / np.exp(et)])
    return to_engineering(pd.DataFrame({"e": eng_e, "s": eng_s}), "stress_strain", "e", "s")


def test_saturating_voce_export_strictly_increasing():
    import numpy as np
    from materialfit.ansys_export import workbench_csv
    a = analyze(_voce_saturating_curve(), alpha=0.0)
    rows = [list(map(float, ln.split(","))) for ln in workbench_csv(a.table).splitlines()[1:]]
    t = np.array(rows)
    assert np.all(np.diff(t[:, 0]) > 0) and np.all(np.diff(t[:, 1]) > 0)
    assert t[-1, 0] >= 1.0


def test_table_passes_through_fracture_point():
    import numpy as np
    a = analyze(_curve(), reduction_area=0.6)
    tab, src = _tab(a)
    eps_pf = a.extrap.fracture[0]
    i = int(np.argmin(np.abs(tab[:, 0] - eps_pf)))
    assert tab[i, 0] == pytest.approx(eps_pf, abs=1e-9) and src[i] == "tahmin"


def test_invalid_z_keeps_user_alpha():
    a = analyze(_curve(), reduction_area=0.01, alpha=0.8)
    assert a.extrap.alpha == 0.8 and a.extrap.alpha_source == "kullanıcı"


def test_undetermined_alpha_message(monkeypatch):
    import materialfit.pipeline as pl
    monkeypatch.setattr(pl, "alpha_for_point", lambda *a, **k: (0.5, "undetermined"))
    a = pl.analyze(_curve(), reduction_area=0.6)
    assert any("belirlenemedi" in w for w in a.warnings)
    assert not any("sınırlandı" in w for w in a.warnings)


def test_estimate_warning_states_user_alpha():
    a = analyze(_curve(), alpha=0.8)
    w = [x for x in a.warnings if "tahmin" in x]
    assert w and "α = 0,80" in w[0] and "ortalaması" not in w[0]


def test_brittle_material_gives_elastic_results():
    import numpy as np
    e = np.linspace(0, 0.0015, 200)
    s = 200_000 * e - 3e6 * e**2  # slight curvature, fractures before the 0.2 % offset
    a = analyze(to_engineering(pd.DataFrame({"e": e, "s": s}), "stress_strain", "e", "s"))
    assert a.yld is None
    assert a.elastic.E == pytest.approx(200_000, rel=0.05)
    assert a.props.uts == pytest.approx(s.max())
    assert a.hollomon is None and a.ludwik is None and a.extrap is None
    assert len(a.table) == 0
    assert any("gevrek" in w for w in a.warnings)


@pytest.mark.parametrize("nu", [0.5, -0.1])
def test_poisson_ratio_must_be_below_half(nu):
    with pytest.raises(ValueError, match="Poisson"):
        analyze(_curve(), nu=nu)


def test_toe_does_not_shift_true_curve():
    a = analyze(_curve())
    b = analyze(_curve(toe=True))
    assert b.true_stress[-1] == pytest.approx(a.true_stress[-1], rel=1e-4)
    assert b.true_strain[-1] == pytest.approx(a.true_strain[-1], abs=2e-5)


def test_too_few_points_rejected():
    import numpy as np
    e = np.linspace(0, 0.1, 15)
    c = to_engineering(pd.DataFrame({"e": e, "s": np.minimum(200_000 * e, 300 + 1000 * e)}),
                       "stress_strain", "e", "s")
    with pytest.raises(ValueError, match="az veri"):
        analyze(c)
