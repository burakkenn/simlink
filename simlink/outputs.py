"""What each result column means and its unit. The short names stay in results.csv and on screen."""
from __future__ import annotations

OUTPUTS: dict[str, tuple[str, str]] = {
    "kt_net": ("net kesite göre gerilme yığılma katsayısı", "-"),
    "sigma_max": ("delik kenarındaki en büyük σx", "MPa"),
    "sigma_net": ("net kesitteki ortalama gerilme", "MPa"),
    "u_end": ("çekilen uçtaki en büyük x yönü yer değiştirmesi", "mm"),
    "F_max": ("eğrideki en yüksek kuvvet", "N"),
    "F_elastic": ("elastik bölgede, referans uzamadaki ANSYS kuvveti", "N"),
    "uts_sim": ("eğrideki en yüksek mühendislik gerilmesi", "MPa"),
    "dl_at_Fmax": ("en yüksek kuvvetteki uzama", "mm"),
    "max_diff_pct": ("test eğrisinden en büyük gerilme farkı", "%"),
    "uts_diff_pct": ("UTS'nin testten farkı (eksi: ANSYS düşük)", "%"),
    "peak_diff_pct": ("tepe kuvvetinin test ortalamasından farkı (eksi: ANSYS düşük)", "%"),
    "test_peak_min": ("testlerdeki en düşük tepe kuvveti", "N"),
    "test_peak_max": ("testlerdeki en yüksek tepe kuvveti", "N"),
    "seqv_max": ("tepe kuvvetinde modeldeki en yüksek von Mises gerilmesi", "MPa"),
    "epeq_max": ("tepe kuvvetinde modeldeki en büyük eşdeğer plastik gerinim", "-"),
    "eps_f": ("testten tahmin edilen kritik eşdeğer plastik gerinim", "-"),
    "eps_f_min": ("testlere göre en küçük ε_f", "-"),
    "eps_f_max": ("testlere göre en büyük ε_f", "-"),
    "eps_max": ("ulaşılan en büyük eşdeğer plastik gerinim", "-"),
    "crack_dl": ("çatlak başlangıcındaki uzama", "mm"),
    "crack_F": ("çatlak başlangıcındaki kuvvet", "N"),
    "crack_diff_pct": ("çatlak uzamasının testlerdeki ortalama tahmini kopma uzamasından farkı", "%"),
    "crack_place": ("tahmini çatlak başlangıç yeri", ""),
}


def unit(key: str) -> str:
    return OUTPUTS.get(key, ("", ""))[1]


def with_unit(key: str) -> str:
    """'F_max [N]'; the bare name when it has no unit."""
    u = unit(key)
    return f"{key} [{u}]" if u not in ("", "-") else key
