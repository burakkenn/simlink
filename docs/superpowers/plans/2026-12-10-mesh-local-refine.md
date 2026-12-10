# Gelişmiş ağ kontrolü (yerel değerler + "Ağı bir adım daha sıklaştır") Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Çekme/yassı/çentikli şablonlarında F_max anındaki en yüksek gerilme ve en büyük plastik gerinimi her ağ adımında izlemek, oturmayan varsa uyarmak ve kullanıcının isteğiyle kaldığı ağın bir incesini çözmek; 3+ ağda Richardson tahmini göstermek.

**Architecture:** Saf hesaplar (`simlink/meshstats.py`) → şablonlar yerel değerleri `solve` çıktısına koyar → `runner` ağ geçmişine yazar, bayrak/Richardson/sıklaştırılabilirlik hesaplar ve ayrı bir `refine_study` döngüsü sunar → `Job.refine` + `POST /api/run/refine` → MeshCard/rapor gösterir.

**Tech Stack:** Python 3.14, PyMAPDL, FastAPI, pandas; Svelte 5 + TypeScript, vitest, Playwright (msedge).

**Spec:** `docs/superpowers/specs/2026-12-10-mesh-local-refine-design.md` (önizlemeler aynı klasörde)

## Global Constraints

- Sınır %2 (`runner.MESH_LIMIT_PCT = 2.0`); otomatik Çöz'ün durma kuralı DEĞİŞMEZ (ana çıktı, `MAX_LEVEL = 3`).
- Butonla en fazla 6 ağ: `MAX_REFINE_LEVEL = 5` (seviye 0–5).
- İzlenen yerel değerler: `seqv_max` "en yüksek gerilme" (MPa), `epeq_max` "en büyük plastik gerinim" (–); F_max'ın olduğu sonuç adımında, bütün modelde en büyük değer. Plaka: yerel değer yok.
- `mesh_dim`: plaka/çekme/çentikli 2, yassı 3. Richardson oranı eleman sayılarından: r = (n_ince/n_kaba)^(1/mesh_dim).
- Bayrak metni tam olarak: `"yerel değer oturmadı"`.
- Durdurma/çökme sırasında önceki ağdaki sonuçlar asla silinmez; mesaj: `"Ağ sıklaştırma yarıda kesildi; bu durum önceki ağda kaldı."`
- UI metinleri (önizlemeyle aynı): buton `"Ağı bir adım daha sıklaştır"`; yanında `"{N}. ağ · tahmini {süre}"`; "en fazla 6. ağa kadar" YAZILMAZ; sınırda `"En ince ağa ({N}. ağ) ulaşıldı."`; hepsi oturunca `"✔ {N}. ağda hepsi oturdu (sınır %2). Grafik, tablo ve resimler bu ağdan."`; Richardson satırı `"Sonsuz ince ağda tahmini değer (Richardson): ..."`.
- Aynı anda tek iş (Çöz / sıklaştırma / ters çözüm birbirini bekler; mevcut `BUSY_MSG`).
- Sahte sunucu çalıştırırken `SIMLINK_OUT_ROOT` scratchpad'e; önizlemeler açık tema.

## Review Focus

1. Eski çalışmalar / plaka: `mesh` satırlarında `local` yoksa ya da şablonun yerel değeri yoksa kart ve rapor bugünkü gibi görünmeli, hata vermemeli. → Task 5 (rapor, eski klasör) ve Task 6 (vitest: plaka satırı) testleri.
2. Taramada karışık durumlar (biri "geçersiz", biri "tamam" ama oturmuş, biri oturmamış): sadece uygun olan sıklaştırılır, diğerlerinin satırı/dosyası aynen kalır. → Task 3 `test_refine_only_touches_eligible_cases`.
3. Yeni ağ çözülemezse: önceki sonuç korunur, `refine_failed` işaretlenir, buton bir daha çıkmaz. → Task 3 `test_refine_convergence_error_keeps_previous`.
4. Sıklaştırma sırasında Durdur / ANSYS ölümü: önceki sonuçlar yerinde, mesaj eklenir, durum "hata" olmaz. → Task 3 `test_refine_stop_keeps_previous_results`, Task 4 `test_refine_stop_via_api`.
5. Sınır (seviye 5) ve salınan değerler: sınırda buton yok; Richardson salınımda `None`. → Task 1 ve Task 3 testleri.

---

### Task 1: Saf ağ hesapları (`simlink/meshstats.py`)

**Files:**
- Create: `simlink/meshstats.py`
- Test: `tests/test_meshstats.py`

**Interfaces:**
- Produces:
  - `change_pct(before: float | None, now: float | None) -> float | None` — |now−before|/|before|·100; before 0/None ya da now None → None.
  - `richardson(values: list[float], n_elem: list[int], dim: int) -> float | None` — son üç değer/eleman sayısıyla f∞; 3'ten az, eleman sayısı eksik, farklar zıt işaretli ya da sıfır → None.
  - `next_seconds(mesh: list[dict]) -> float | None` — son ağın `seconds` × (n_son/n_önceki)^1.2; iki ağ yoksa ya da `seconds`/`n_elem` eksikse None.

- [ ] **Step 1: Write the failing tests**

```python
import math
import pytest
from simlink.meshstats import change_pct, next_seconds, richardson

def test_change_pct():
    assert change_pct(100.0, 103.1) == pytest.approx(3.1)
    assert change_pct(0.0, 1.0) is None and change_pct(None, 1.0) is None and change_pct(1.0, None) is None

def test_richardson_recovers_known_limit_2d():
    # f = 10 + 4 h^2, h halves each step (2D: elements x4)
    h = [1.0, 0.5, 0.25]; f = [10 + 4 * x ** 2 for x in h]; n = [100, 400, 1600]
    assert richardson(f, n, 2) == pytest.approx(10.0, rel=1e-9)

def test_richardson_uneven_ratio_3d():
    # f = 5 - 2 h, element counts follow h^-3 with uneven steps
    h = [1.0, 0.7, 0.45]; f = [5 - 2 * x for x in h]; n = [round(1000 / x ** 3) for x in h]
    assert richardson(f, n, 3) == pytest.approx(5.0, rel=1e-3)

def test_richardson_none_when_oscillating_or_short():
    assert richardson([10, 11, 10.5], [100, 400, 1600], 2) is None
    assert richardson([10, 11], [100, 400], 2) is None
    assert richardson([10, 11, 11], [100, 400, 1600], 2) is None
    assert richardson([10, 11, 11.5], [100, None, 1600], 2) is None

def test_richardson_uses_last_three():
    h = [2.0, 1.0, 0.5, 0.25]; f = [3 + h_ ** 2 for h_ in h]; n = [25, 100, 400, 1600]
    assert richardson(f, n, 2) == pytest.approx(3.0, rel=1e-9)

def test_next_seconds():
    mesh = [{"n_elem": 400, "seconds": 2.0}, {"n_elem": 1600, "seconds": 8.0}]
    assert next_seconds(mesh) == pytest.approx(8.0 * 4 ** 1.2)
    assert next_seconds(mesh[:1]) is None
    assert next_seconds([{"n_elem": 400}, {"n_elem": 1600}]) is None
```

- [ ] **Step 2: Run to verify failure** — `.venv/Scripts/python -m pytest tests/test_meshstats.py -q` → FAIL (ModuleNotFoundError).

- [ ] **Step 3: Implement.** Richardson with uneven ratios (Roache / Celik et al. 2008 GCI procedure): ε21 = f2−f1, ε32 = f3−f2 (f3 finest); s = sign(ε32/ε21); r21 = (n2/n1)^(1/dim), r32 = (n3/n2)^(1/dim); fixed-point iterate p = |ln|ε32/ε21| + q(p)| / ln r32 with q(p) = ln((r32^p − s)/(r21^p − s)), start p from the equal-ratio formula, 50 iterations or |Δp| < 1e-9; then f∞ = f3 + (f3−f2)/(r32^p − 1). Return None if s < 0, ε21 or ε32 is 0, p not finite or p ≤ 0.

- [ ] **Step 4: Run** — same command → 6 passed.

- [ ] **Step 5: Commit** — `git add simlink/meshstats.py tests/test_meshstats.py; git commit -m "feat(mesh): saf ağ hesapları — değişim, Richardson, süre tahmini"`

---

### Task 2: Şablonlar yerel değerleri üretir (gerçek + sahte)

**Files:**
- Modify: `simlink/templates/plate.py` (sınıf öznitelikleri), `simlink/templates/tensile.py` (`solve`, yeni `_local_at_peak`), `simlink/templates/flat.py` (`mesh_dim = 3`), `webapi/fake.py` (`FakeSolve.solve`)
- Test: `tests/test_tensile.py`, `tests/test_flat.py`, `tests/test_notched.py`, `tests/test_api.py` (sahte)

**Interfaces:**
- Produces (her şablon sınıfında):
  - `local_outputs: list[tuple[str, str, str]]` — (anahtar, etiket, birim). Plaka `[]`; TensileTemplate (ve alt sınıfları Flat/Notched) `[("seqv_max", "en yüksek gerilme", "MPa"), ("epeq_max", "en büyük plastik gerinim", "")]`.
  - `mesh_dim: int` — Plate/Tensile/Notched 2, Flat 3.
  - `solve(...)` çıktısında `seqv_max`, `epeq_max` (float) — tensile ailesinde; ConvergenceError'ın `outputs`'unda olmak zorunda değil.
- Sahte (`FakeSolve.solve`): tensile ailesinde `seqv_max = 1.1 * uts_sim * (1 + 0.05 / 2 ** mesh_level)`, `epeq_max = 0.08 * (1 + 0.5 / 3 ** mesh_level)` — F_max (stiff = 1+0.03/4^L) Çöz'de 3. ağda (seviye 2) oturur; o anda epeq son değişimi ~%9,5 → buton görünür; 4. ağda ~%3,4 (buton yine), 5. ağda ~%1,2 → hepsi oturur. seqv hep %2 altında kalır (2.→3. ağ ~%1,2).

- [ ] **Step 1: Failing tests**

```python
# tests/test_tensile.py
def test_local_outputs_declared():
    from simlink.templates.plate import PlateTemplate
    from simlink.templates.flat import FlatTensileTemplate
    from simlink.templates.notched import NotchedTemplate
    from simlink.templates.tensile import TensileTemplate
    assert PlateTemplate.local_outputs == [] and PlateTemplate.mesh_dim == 2
    keys = [k for k, _, _ in TensileTemplate.local_outputs]
    assert keys == ["seqv_max", "epeq_max"]
    assert NotchedTemplate.local_outputs == TensileTemplate.local_outputs and NotchedTemplate.mesh_dim == 2
    assert FlatTensileTemplate.mesh_dim == 3

# tests/test_api.py (fake)
def test_fake_tensile_gives_local_outputs(fake_client):
    s = _tensile_run(fake_client)
    out = s["rows"][0]["outputs"]
    assert out["seqv_max"] > out["uts_sim"] and 0 < out["epeq_max"] < 1
```

Gerçek ANSYS testi (`@pytest.mark.mapdl`, `tests/test_tensile.py`): `test_tensile_real_local_outputs` — yuvarlak varsayılan numune, seviye 0: `0 < epeq_max < 2` ve `seqv_max` testteki UTS'nin 0.8–3 katı arasında; `test_notched.py`'de aynı kontrol çentikli varsayılan için.

- [ ] **Step 2: Run** `.venv/Scripts/python -m pytest tests/test_tensile.py tests/test_api.py -k "local" -q` → FAIL.

- [ ] **Step 3: Implement.** `TensileTemplate._local_at_peak(m, curve_kept_len: int, f_max_index: int) -> dict`: `m.post1()`; `m.set(nset=self._sets[f_max_index])` (index of F_max in `out["curve"]`; `_sets` aligns with curve points; if that set is None use `picture_set_for`); `m.allsel()`; `m.nsort("S", "EQV")`; `seqv = float(m.get_value("SORT", 0, "MAX"))`; `m.nsort("EPPL", "EQV")`; `epeq = float(m.get_value("SORT", 0, "MAX"))`; `m.nusort()`; `m.finish()`. Call it in `solve` after `_outputs`, wrapped so any exception leaves the keys out (results never cost). Notched/Flat inherit.

- [ ] **Step 4: Run** same → PASS; then `pytest -q` whole suite green.

- [ ] **Step 5: Run real ANSYS (VPN)** `$env:SIMLINK_MAPDL="1"; .venv/Scripts/python -m pytest -m mapdl -k local -q` → 2 passed. If VPN is off, record "mapdl local tests not run" in the ledger and continue.

- [ ] **Step 6: Commit** `feat(mesh): şablonlar F_max anında en yüksek gerilme ve plastik gerinimi verir`

---

### Task 3: Çözücü — ağ geçmişi, bayrak, Richardson ve `refine_study`

**Files:**
- Modify: `simlink/runner.py`
- Test: `tests/test_runner.py`

**Interfaces:**
- Consumes: Task 1 fonksiyonları; Task 2 `local_outputs`, `mesh_dim`.
- Produces:
  - `MAX_REFINE_LEVEL = 5`, `REFINE_STOPPED_MSG = "Ağ sıklaştırma yarıda kesildi; bu durum önceki ağda kaldı."`
  - Ağ geçmişi satırı: `{"level", "n_elem", "value", "local": {key: float|None}, "seconds": float}`; çözülemeyen sıklaştırma satırı `{"level", "n_elem": None, "value": None, "local": {}, "seconds", "failed": True}`.
  - `CaseResult` yeni alanlar: `unsettled: list[str]` (oturmayan izlenen anahtarlar; ana çıktı dahil olabilir), `richardson: dict[str, float | None]` (≥3 başarılı ağda; anahtarlar ana çıktı + yereller), `next_seconds: float | None`, `can_refine: bool`, `refine_failed: bool`.
  - `_settle(template, res) -> None`: yukarıdaki alanları ve `"yerel değer oturmadı"` bayrağını (yalnız bir YEREL anahtar oturmadıysa) son iki başarılı ağdan yeniden hesaplar. `can_refine = status == "tamam" and not refine_failed and mesh_level < MAX_REFINE_LEVEL and bool(unsettled)`.
  - `refine_study(template, cases, results, folder, mapdl_factory=start_mapdl, meta=None, on_update=lambda results, folder: None) -> list[CaseResult]` — `can_refine` olan her durumu `mesh_level + 1`'de çözer; başarıda çıktılar/eğri/referans/bayraklar yeni ağdan, resimler yeniden; her durumdan sonra `_write` + `on_update`. `on_update` bir istisna fırlatırsa (durdurma) ya da ANSYS ölürse: kalan uygun durumlar önceki sonuçlarını korur, `message = REFINE_STOPPED_MSG`, durum değişmez; klasör yazılır, istisna yeniden fırlatılır (ölüm hariç: ölümde kalanlar aynı mesajla işaretlenir ve döngü biter).
  - `_write` ek olarak `ag_gecmisi.csv`'ye her yerel anahtar için bir sütun ve `sure_s` yazar.

- [ ] **Step 1: Failing tests** (sahte şablonla, mevcut `tests/test_runner.py` desenindeki gibi bir `FakeTemplate` ile; seviyeye göre değer üreten, `local_outputs`, `mesh_dim = 2`):

```python
def test_history_has_local_values_and_flag(tmp_path):
    # main settles at level 1 (<2 %), local epeq changes 10 % → flag, unsettled, can_refine
    res, _ = run_study(T(main=[100, 101], epeq=[0.10, 0.11]), [P], mapdl_factory=fake, out_root=tmp_path)
    r = res[0]
    assert r.mesh[1]["local"]["epeq_max"] == pytest.approx(0.11) and "seconds" in r.mesh[1]
    assert "yerel değer oturmadı" in r.flags and r.unsettled == ["epeq_max"] and r.can_refine

def test_refine_adds_one_level_and_clears_flag(tmp_path):
    t = T(main=[100, 101, 101.1], epeq=[0.10, 0.11, 0.111])
    res, folder = run_study(t, [P], mapdl_factory=fake, out_root=tmp_path)
    res = refine_study(t, [P], res, folder, mapdl_factory=fake)
    r = res[0]
    assert r.mesh_level == 2 and len(r.mesh) == 3 and r.unsettled == [] and not r.can_refine
    assert "yerel değer oturmadı" not in r.flags and r.richardson["epeq_max"] is not None
    mh = pd.read_csv(folder / "ag_gecmisi.csv", encoding="utf-8-sig")
    assert list(mh["ag"]) == [1, 2, 3] and "epeq_max" in mh.columns

def test_refine_only_touches_eligible_cases(tmp_path): ...
    # three cases: one invalid, one settled, one unsettled → only the third gains a mesh row;
    # results.csv rows 1-2 unchanged (compare before/after dicts)

def test_refine_convergence_error_keeps_previous(tmp_path): ...
    # level 2 raises ConvergenceError → outputs/mesh_level same as before, refine_failed True,
    # can_refine False, last mesh row has failed=True

def test_refine_stop_keeps_previous_results(tmp_path): ...
    # two unsettled cases; on_update raises StopRequested-like exception after the first →
    # first refined, second keeps old outputs with message REFINE_STOPPED_MSG, status "tamam"

def test_main_unsettled_again_keeps_button(tmp_path):
    # refine settles epeq but main jumps 3 % → unsettled == ["<main>"], can_refine True,
    # "yerel değer oturmadı" not in flags

def test_limit_level_has_no_button(tmp_path):
    # a case already at MAX_REFINE_LEVEL with an unsettled local → can_refine False
```

(Executor writes the `...` bodies exactly as their comments state.)

- [ ] **Step 2: Run** `.venv/Scripts/python -m pytest tests/test_runner.py -q` → new tests FAIL.
- [ ] **Step 3: Implement** in `runner.py` per Interfaces; time each `template.solve` with `time.monotonic()`; `_solve_case` records `local` from `out` for keys in `template.local_outputs` (missing → None), then calls `_settle`. Reference/`ağ yetersiz` re-evaluation after refine reuses the existing logic (factor it into a helper used by both `_solve_case` and refine).
- [ ] **Step 4: Run** whole suite `pytest -q` → green.
- [ ] **Step 5: Commit** `feat(mesh): ağ geçmişinde yerel değerler, 'yerel değer oturmadı' ve refine_study`

---

### Task 4: İş ve API

**Files:**
- Modify: `webapi/jobs.py`, `webapi/serialize.py`, `webapi/main.py`
- Test: `tests/test_api.py` (ya da yeni `tests/test_refine_api.py`)

**Interfaces:**
- Consumes: Task 3 `refine_study`, CaseResult alanları.
- Produces:
  - `case_json` ek anahtarlar: `unsettled`, `richardson`, `next_seconds`, `can_refine`, `refine_failed`; `mesh` satırları `local`, `seconds`, `failed` taşır.
  - `Job` son çalışmayı tutar (`template, cases, results, folder, meta`); `Job.refine(mapdl_factory) -> None` (meşgulse `RuntimeError(BUSY_MSG)`, son çalışma yoksa ya da `can_refine` hiçbirinde yoksa `RuntimeError("Sıklaştırılacak bir durum yok.")`). Durum yanıtında `mode: "solve" | "refine"`, sıklaştırmada `n` = sıklaştırılacak durum sayısı, `i` = biten. Durdurma `stop()` ile aynı; sonuç durumu `durduruldu`, ama satırlar önceki sonuçlarla döner.
  - `/api/templates` her şablon için `local_outputs` (liste of [anahtar, etiket, birim]) ve `mesh_dim` döner.
  - `POST /api/run/refine` → `job.status()`; ters çözüm sürüyorsa 409 `BUSY_MSG`; `RuntimeError` → 409 (meşgul) / 400 (yok) `ApiError(..., "run")`.

- [ ] **Step 1: Failing tests (sahte sunucu, `fake_client`)**

```python
def test_refine_via_api_adds_a_mesh(fake_client):
    s = _tensile_run(fake_client)
    row = s["rows"][0]
    assert "yerel değer oturmadı" in row["flags"] and row["can_refine"] and row["next_seconds"] is not None
    r = fake_client.post("/api/run/refine"); assert r.status_code == 200 and r.json()["mode"] == "refine"
    s2 = wait_done(fake_client)
    assert s2["state"] == "bitti" and s2["rows"][0]["mesh_level"] == row["mesh_level"] + 1

def test_refine_nothing_to_do_is_400(fake_client):  # plate run: no locals, settled
    ...

def test_refine_while_calibrating_is_409(fake_client): ...
def test_refine_stop_via_api(fake_client): ...  # stop right after start → state durduruldu, rows keep outputs, none "hata"
```

- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4:** whole suite green.
- [ ] **Step 5: Commit** `feat(mesh): POST /api/run/refine ve sıklaştırma işi`

---

### Task 5: Rapor

**Files:**
- Modify: `simlink/report.py` (Ağ yakınsaması bölümü)
- Test: `tests/test_report.py`

**Interfaces:**
- Consumes: `ag_gecmisi.csv` yerel sütunları (Task 3), `results.csv` uyarılar.
- Produces: ağ bölümünde, yerel sütunu olan klasörlerde ikinci tablo "Durum {i}: ağ adımları" (`ağ | eleman | ana çıktı | değişim % | <her yerel etiket> | değişim %`) ve ≥3 başarılı ağda Richardson paragrafı `"Sonsuz ince ağda tahmini değer (Richardson): ..."`; "Sonuç" sütunu `yerel değer oturmadı` bayrağını da gösterir.

- [ ] **Step 1: Failing tests** — `test_report_mesh_table_has_local_columns` (sahte tensile çalıştır + `/api/run/refine` + rapor: tabloda "en büyük plastik gerinim" başlığı ve "Richardson" geçen paragraf); `test_report_old_folder_without_locals` (yerel sütunsuz eski `ag_gecmisi.csv` ile `build` hata vermez, ek tablo yok).
- [ ] **Step 2–4:** fail → implement → green suite. **Step 5: Commit** `feat(mesh): raporda yerel değerler ve Richardson`

---

### Task 6: Arayüz

**Files:**
- Modify: `web/src/lib/api.ts`, `web/src/lib/store.svelte.ts`, `web/src/lib/view.ts`, `web/src/components/MeshCard.svelte`, `web/src/components/TopStrip.svelte` (ya da `jobText`'in kullanıldığı yer)
- Test: `web/src/lib/view.test.ts`, `web/src/lib/store.test.ts`, `web/e2e/smoke.spec.ts`

**Interfaces:**
- Consumes: Task 4 JSON.
- Produces:
  - `api.ts`: `MeshStep` += `local?: Record<string, number | null>; seconds?: number; failed?: boolean`; `CaseRow` += `unsettled?: string[]; richardson?: Record<string, number | null>; next_seconds?: number | null; can_refine?: boolean; refine_failed?: boolean`; `JobStatus` += `mode?: 'solve' | 'refine'`; `refineRun = () => post<JobStatus>('/api/run/refine')`. `TemplateInfo` += `local_outputs: [string, string, string][]; mesh_dim: number` (Task 4'ün `/api/templates` eki).
  - `view.ts`: `timeRange(seconds: number | null | undefined): string` — `<60` → `"1 dk'dan az"`, aksi halde dakika m=ceil(s/60): `"{m}–{2m} dk"`; ≥60 dk → saat aynı kalıpla `"{h}–{2h} sa"`. `refineNote(rows: CaseRow[], idx: number, labels): string` uyarı metni (önizlemedeki gibi: "⚠ Kuvvet N. ağda oturdu, ama ... hâlâ %X değişiyor (sınır %2). Bu sayılara henüz güvenme."; ana çıktı da oturmadıysa onu da sayar). `jobText` `mode === 'refine'` iken `"Ağ sıklaştırılıyor · i/n"`.
  - `store`: `async refineMesh()` — `startRun` gibi; hata `field: 'run'`.
  - MeshCard: önizleme 1/2'deki tablo sütunları, uyarı + buton (`can_refine` olan bir satır varsa; birden çok uygun durum varsa buton altında `"{k} durum sıklaştırılacak"`), sınırda/`refine_failed`'da metinler, "hepsi oturdu", Richardson satırı. Plaka (`local_outputs` boş) → bugünkü görünüm.

- [ ] **Step 1: Failing vitest** — `timeRange`: `(30) → "1 dk'dan az"`, `(90) → "2–4 dk"`, `(4000) → "2–4 sa"`; `jobText({mode:'refine', state:'çözülüyor', i:1, n:2,...}) → "Ağ sıklaştırılıyor · 1/2"`; `refineNote` örnek satırla önizleme metni; store `refineMesh` `startRun` desenine uyar.
- [ ] **Step 2–4:** fail → implement → `npx vitest run` green, `npx svelte-check` 0 hata/0 uyarı.
- [ ] **Step 5: e2e** — `test('mesh: a local value not settled, refine one more mesh', ...)`: Çekme (ornek_celik, D 10, L0 50) Çöz → MeshCard'da "en büyük plastik gerinim" başlığı ve "Ağı bir adım daha sıklaştır" görünür, "en fazla" metni yok → bas → tablo satır sayısı +1 → "hepsi oturdu" ya da buton tekrar (sahte sayılarla Çöz 3 ağda biter, 4. ağdan sonra buton yine görünür, 5. ağda oturur: iki kez bas, sonra "5. ağda hepsi oturdu" + "Richardson"). Plaka testinde MeshCard'da yeni sütun yok.
- [ ] **Step 6:** `npm run build` (web/dist) → `npx playwright test` green.
- [ ] **Step 7: Önizleme kontrolü** — sahte sunucuda açık temada MeshCard ekran görüntüsü al, onaylı önizlemeyle karşılaştır (metinler aynı).
- [ ] **Step 8: Commit** `feat(mesh): MeshCard yerel değerler, sıklaştırma butonu, Richardson` (web/dist dahil)

---

### Task 7: Belgeler ve gerçek ANSYS denemesi

**Files:**
- Modify: `README.md` (Ağ yakınsaması bölümü: yerel değerler, buton, Richardson; "Ağ kontrolü yalnızca ana çıktıya bakar" sınırı güncellenir), spec'e "Sonradan eklenenler".

- [ ] **Step 1:** README güncelle.
- [ ] **Step 2 (VPN açıksa):** gerçek ANSYS'te yuvarlak çekme varsayılan + çentikli AP50 r3.18 için Çöz → yerel değer değişimlerini ve bir sıklaştırmanın süresini spec'e yaz. VPN kapalıysa kullanıcıya bildir, adımı atla.
- [ ] **Step 3:** `pytest -q`, `npx vitest run`, `npx playwright test` hepsi yeşil.
- [ ] **Step 4: Commit** `docs(mesh): README ve ölçülen değerler`
