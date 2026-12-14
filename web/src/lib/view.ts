import type { CalibStatus, CaseRow, JobStatus, MeshStep } from './api';
import { fmt } from './format';
import { t, tr } from './i18n.svelte';

/** Top-strip text for the job state. No "ready": ANSYS is only tried when Çöz is pressed. */
export function jobText(j: JobStatus | null, templateKey?: string): string {
  const busy = !!j && (j.state === 'ANSYS açılıyor' || j.state === 'çözülüyor');
  // a finished run of the other template says nothing about this screen
  if (!j || j.state === 'boşta' || (!busy && templateKey && j.template !== templateKey)) return t('Boşta · çözümde İTÜ VPN gerekir');
  if (j.stopping) return stopText(j);
  if (j.state === 'ANSYS açılıyor') return t('ANSYS açılıyor…');
  if (j.state === 'çözülüyor') return j.mode === 'refine' ? t('Ağ sıklaştırılıyor · {i}/{n}', { i: j.i, n: j.n }) : t('Çözülüyor · {i}/{n}', { i: j.i, n: j.n });
  if (j.state === 'bitti') return t('Bitti');
  if (j.state === 'durduruldu') return t('Durduruldu');
  return t('Hata');
}

/** Stop takes effect between cases; while ANSYS is still starting there is no case yet. */
export function stopText(j: JobStatus): string {
  return j.state === 'ANSYS açılıyor' ? t('Durduruluyor… (ANSYS açılınca)') : t('Durduruluyor… (bu durum bitince)');
}

/** The run card shows run errors; "genel" ones get their own line under it (App). */
export function runCardError(e: { message: string; field: string } | null): string | null {
  return e && (e.field === 'run' || e.field === 'fracture') ? e.message : null;
}

export const TEMPLATE_NAMES: Record<string, string> = {
  plate: 'Delikli plaka', tensile: 'Çekme numunesi', notched: 'Çentikli çekme', flat: 'Yassı çekme',
};

/** Templates that pull a smooth specimen (round or flat): one "Çekme numunesi" tab, test comparison, ters çözüm. */
/** a smooth specimen pulled in tension; a job before its first solve has no template (null) */
export const isTensile = (key: string | null | undefined): key is 'tensile' | 'flat' => key === 'tensile' || key === 'flat';

/** Whole Çöz of the flat model on real ANSYS (2026-12-09): Al 6061 ASTM E8 8.8 min, steel defaults ~20 min. */
export const FLAT_SOLVE_MIN = '10–20';

// flat: tried on real Al6061 T_020_E_2 (2026-12-10, 4.8 % -> 0.9 %); round: no real test yet
export function inverseNote(key: string): string {
  return key === 'flat'
    ? t('Not: Yassı numunede gerçek bir Al6061 testiyle denendi: boyun sonrası kısımda testle ortalama fark %0.9 oldu. Yine de grafiklere bakıp sonucu kendin kontrol et.')
    : t('Not: Bu özellik henüz gerçek bir çekme testiyle doğrulanmadı. Kullanmadan önce grafiklere bakıp sonucu kendin kontrol et.');
}

export function inverseTimeText(key: string): string {
  return key === 'flat'
    ? t('Yassı numunede her deneme yaklaşık 5–10 dakika sürdüğü için yaklaşık 1–2 saat sürer.')
    : t('Yaklaşık 10–20 dakika sürer.');
}

export const solved = (rows: CaseRow[]) => rows.filter((r) => (r.status === 'tamam' || r.status === 'yakınsamadı') && Object.keys(r.outputs).length > 0);

export function heywood(dw: number): number {
  return 2 + (1 - dw) ** 3;
}

export const PICTURE_LABELS: Record<string, string> = {
  vonmises: 'von Mises gerilmesi',
  plastic: 'Eşdeğer plastik gerinim',
  deform: 'Yer değiştirme',
};

/** The run folder rides along so the browser never shows the previous run's image. */
export function pictureUrl(folder: string, name: string, version?: number | null, lang = 'tr'): string {
  const v = version == null ? '' : `&v=${version}`; // a refine rewrites the same file: new mesh, new URL
  return `/api/run/picture/${name}?run=${encodeURIComponent(folder)}${v}${lang === 'en' ? '&lang=en' : ''}`;
}

/** "d=15": only the parameters that differ between the rows. */
export function caseBits(rows: CaseRow[], i: number): string {
  const keys = Object.keys(rows[i].params).filter((k) => rows.some((r) => r.params[k] !== rows[i].params[k]));
  return keys.map((k) => `${k}=${fmt(rows[i].params[k])}`).join(', ');
}

/** "Durum 2 — d=15" */
export function caseLabel(rows: CaseRow[], i: number): string {
  const bits = caseBits(rows, i);
  return `${t('Durum {n}', { n: i + 1 })}${bits ? ' — ' + bits : ''}`;
}

/** "dosya.csv: message": the file's name stays, the message is translated. */
export function fileError(message: string): string {
  const all = tr(message);
  const m = all === message ? /^(.+?\.\w+): (.+)$/s.exec(message) : null;
  return m ? `${m[1]}: ${tr(m[2])}` : all;
}

export type Origin = 'test' | 'elle';

/** Label next to a template box: where its value came from. Turkish: inputs.json keeps it; the screen translates. */
export function paramBadge(origin: Origin | undefined, missing: string | undefined): { text: string; warn: boolean } | null {
  if (origin === 'elle') return { text: 'elle', warn: false };
  if (origin === 'test') return { text: 'testten', warn: false };
  if (missing) return { text: missing, warn: true };
  return null;
}

/** Flags as the user reads them; the stored name (results.csv, code) stays. "ağ yakınsamadı" there means the solver
 *  failed on the finer mesh, not that the result still depends on the mesh ("ağ yetersiz"). */
const FLAG_LABELS: Record<string, string> = { 'ağ yakınsamadı': 'sık ağ çözülemedi', 'yerel değer oturmadı': 'yerel değerler yakınsamadı' };
export const flagText = (flag: string): string => tr(FLAG_LABELS[flag] ?? flag);

const MESH_BAD = ['ağ yetersiz', 'ağ yakınsamadı'];
const meshed = (r: CaseRow) => (r.mesh?.length ?? 0) > 0 && r.mesh_level != null;

/** "3 ✓" (settled on the 3rd mesh) or "4 !" (flagged); empty for rows without a mesh history. */
export function meshStep(r: CaseRow): string {
  if (!meshed(r)) return '';
  const mark = r.flags.some((f) => MESH_BAD.includes(f)) ? '!' : r.mesh_change_pct == null ? '–' : '✓';
  return `${(r.mesh_level as number) + 1} ${mark}`;
}

/** One line for the run card. */
export function meshSummary(rows: CaseRow[]): string {
  const done = rows.filter(meshed);
  if (!done.length) return '';
  const n = (r: CaseRow) => (r.mesh_level as number) + 1;
  const failed = rows.some((r) => !meshed(r) && r.status !== 'geçersiz'); // solved but never settled: yakınsamadı / hata
  if (done.length === 1 && !failed) {
    const r = done[0];
    if (r.flags.includes('ağ yakınsamadı')) {
      return r.flags.includes('ağ yetersiz') && r.mesh_change_pct != null
        ? t('Ağ: {m}. adım çözülemedi, {n}. ağ kullanıldı — son fark %{v}, sınırın (%2) üstünde',
          { m: n(r) + 1, n: n(r), v: r.mesh_change_pct.toFixed(1) })
        : t('Ağ: {m}. adım çözülemedi, {n}. ağ kullanıldı', { m: n(r) + 1, n: n(r) });
    }
    if (r.flags.includes('ağ yetersiz')) return t('Ağ: {n}. adımda da yakınsamadı', { n: n(r) });
    if (r.mesh_change_pct == null) return t('Ağ: {n} ağ çözüldü, sonuç sıfır olduğu için fark ölçülemedi', { n: r.mesh!.length });
    return t('Ağ: {n}. adımda yakınsadı', { n: n(r) });
  }
  const bad = done.filter((r) => r.flags.some((f) => MESH_BAD.includes(f))).length;
  if (bad) return t('Ağ: {n} durumda yetersiz', { n: bad });
  const unmeasured = done.filter((r) => r.mesh_change_pct == null).length;
  if (unmeasured) return t('Ağ: {n} durumda fark ölçülemedi', { n: unmeasured });
  const most = { n: Math.max(...done.map(n)) };
  return failed ? t('Ağ: çözülenlerin hepsi yakınsadı (en çok {n}. adım)', most) : t('Ağ: hepsi yakınsadı (en çok {n}. adım)', most);
}

/** y range of the mesh chart: at least ±3 % around the chosen value, so a tiny change looks tiny. */
export function meshRange(values: number[], chosen: number): [number, number] {
  const half = Math.abs(chosen) * 0.03 || 1; // a zero value still gets a visible band
  const lo = Math.min(...values, chosen - half), hi = Math.max(...values, chosen + half);
  const pad = values.some((v) => v < chosen - half || v > chosen + half) ? (hi - lo) * 0.08 : 0;
  return [lo - pad, hi + pad];
}

const one = (v: number) => v.toFixed(1);

/** The sentence under the ters çözüm charts. */
export function fitSummary(s: CalibStatus): string {
  const b = s.best;
  if (!b) return '';
  if (b.worse && s.old_pct != null && one(b.pct) === one(s.old_pct))
    return t('Eski tahmin zaten en iyisi (testle fark %{v}); değiştirmeye gerek yok.', { v: one(s.old_pct) });
  if (b.worse && s.old_pct != null)
    return t('! Bulunan eğri eski tahminden iyi değil (fark %{v}, eskisi %{u}); eski tahmin kalıyor.', { v: one(b.pct), u: one(s.old_pct) });
  if (s.state === 'durduruldu') return t('Durduruldu: {n} denemede en iyi ortalama fark %{v}.', { n: s.i, v: one(b.pct) });
  const edge = b.edge ? ' ' + t('Ayar ucuna dayandı: formül bu teste yetmeyebilir.') : '';
  if (!b.settled) return t('! Yeterli uyum sağlanamadı — en iyi ortalama fark %{v} (sınır %2).', { v: one(b.pct) }) + edge;
  return (s.old_pct == null
    ? t('✔ {n} denemede uyum sağlandı: tepeden sonra testle ortalama fark %{v}.', { n: s.i, v: one(b.pct) })
    : t('✔ {n} denemede uyum sağlandı: tepeden sonra testle ortalama fark %{v} (eski tahminle %{u}).', { n: s.i, v: one(b.pct), u: one(s.old_pct) })) + edge;
}

/** How many leading rows the found table shares with the old one: the part known from the test. */
export function splitKnown(old: [number, number][], neu: [number, number][]): number {
  let k = 0;
  while (k < old.length && k < neu.length && old[k][0] === neu[k][0] && old[k][1] === neu[k][1]) k++;
  return k;
}

/** The test goes on past its force peak (≥ 3 points before a fracture drop), like calibrate.target_range. */
export function hasPostPeak(curve: [number, number][] | null | undefined): boolean {
  if (!curve || curve.length < 2) return false;
  let i = 0;
  curve.forEach((q, n) => { if (q[1] > curve[i][1]) i = n; });
  const peak = curve[i][1];
  let end = curve.length - 1;
  for (let n = i; n < curve.length - 1; n++) {
    if (curve[n + 1][1] - curve[n][1] < -0.05 * peak) { end = n; break; }
  }
  return end - i >= 3;
}

/** A rough solve time as a range: "1 dk'dan az", "2–4 dk", "2–4 sa". */
export function timeRange(seconds: number | null | undefined): string {
  if (seconds == null || !Number.isFinite(seconds)) return '';
  if (seconds < 60) return t("1 dk'dan az");
  const m = Math.ceil(seconds / 60);
  if (m < 60) return t('{a}–{b} dk', { a: m, b: 2 * m });
  const h = Math.ceil(seconds / 3600);
  return t('{a}–{b} sa', { a: h, b: 2 * h });
}

const pct1 = (v: number | null) => (v == null ? '—' : v.toFixed(1));

export const LOCAL_LABELS: Record<string, string> = { seqv_max: 'en yüksek von Mises gerilmesi', epeq_max: 'en büyük eşdeğer plastik gerinim' };

/** % change of a watched value between the last two meshes that solved. */
export function lastChange(mesh: MeshStep[] | undefined, key: string | null): number | null {
  const ok = (mesh ?? []).filter((m) => !m.failed);
  if (ok.length < 2) return null;
  const v = (m: MeshStep) => (key === null ? m.value : m.local?.[key] ?? null);
  const a = v(ok[ok.length - 2]), b = v(ok[ok.length - 1]);
  return a == null || b == null || a === 0 ? null : (Math.abs(b - a) / Math.abs(a)) * 100;
}

/** The warning under the mesh table: which watched values still move. place: "boyundaki" / "çentik dibindeki". */
export function refineNote(row: CaseRow, place: string): string {
  const un = row.unsettled ?? [];
  if (!un.length) return '';
  const n = (row.mesh_level ?? 0) + 1;
  const locals = un.filter((k) => k in LOCAL_LABELS)
    .map((k) => `${t(LOCAL_LABELS[k])} (${t('%{v}', { v: pct1(lastChange(row.mesh, k)) })})`);
  const mainMoves = un.some((k) => !(k in LOCAL_LABELS));
  const what = locals.length ? t('{yer} {değerler} @@ağ', { yer: t(place), değerler: locals.reduce((a, b) => t('{a} ve {b} @@liste', { a, b })) }) : '';
  const many = un.length > 1;
  if (mainMoves) {
    const main = t('kuvvet (%{v})', { v: pct1(lastChange(row.mesh, null)) });
    const ne = what ? t('{a} ve {b} @@liste', { a: main, b: what }) : main;
    return many ? t('⚠ {n}. ağda {ne} hâlâ değişiyor (sınır %2). Bu sayılara henüz güvenme.', { n, ne })
      : t('⚠ {n}. ağda {ne} hâlâ değişiyor (sınır %2). Bu sayıya henüz güvenme.', { n, ne });
  }
  return many ? t('⚠ Kuvvet {n}. ağda yakınsadı, ama {ne} hâlâ değişiyor (sınır %2). Bu sayılara henüz güvenme.', { n, ne: what })
    : t('⚠ Kuvvet {n}. ağda yakınsadı, ama {ne} hâlâ değişiyor (sınır %2). Bu sayıya henüz güvenme.', { n, ne: what });
}

/** The folder, CSV and Raporu kaydet show once a run is over and some case was written,
 *  also when it ended in "hata" (ANSYS closed midway): what was solved is still worth a report. */
export function hasSavedResults(j: JobStatus | null, rows: CaseRow[]): boolean {
  if (!j || !j.folder) return false;
  if (j.state === 'bitti' || j.state === 'durduruldu') return true;
  return j.state === 'hata' && rows.length > 0;
}

/** Minutes one case takes on real ANSYS (with its mesh steps): round and notched 1–2, flat 10–20. */
const CASE_MIN: Record<string, [number, number]> = { tensile: [1, 2], notched: [1, 2], flat: [10, 20] };

/** "tahmini süre 4–8 dk" for n cases; '' for the plate (seconds per case). */
export function sweepTime(key: string, n: number): string {
  const m = CASE_MIN[key];
  if (!m || n < 1) return '';
  const lo = m[0] * n, hi = m[1] * n;
  return lo >= 60 ? t('tahmini süre {a}–{b} sa', { a: Math.round(lo / 60), b: Math.round(hi / 60) }) : t('tahmini süre {a}–{b} dk', { a: lo, b: hi });
}

/** The parameters that change between the cases of a sweep, in the template's order. */
export function sweptKeys(rows: CaseRow[]): string[] {
  if (rows.length < 2) return [];
  return Object.keys(rows[0].params).filter((k) => rows.some((r) => r.params[k] !== rows[0].params[k]));
}

/** The case compared to the tests (a sweep compares only the test's own size), or null. */
export function testRow(rows: CaseRow[], key: string): { row: CaseRow; prefix: string } | null {
  const i = rows.findIndex((r) => r.outputs[key] != null);
  if (i < 0) return null;
  return { row: rows[i], prefix: rows.length > 1 ? `${t('Durum {n} (testle aynı ölçü):', { n: i + 1 })} ` : '' };
}
