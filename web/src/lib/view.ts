import type { CalibStatus, CaseRow, JobStatus, MeshStep } from './api';
import { fmt } from './format';

/** Top-strip text for the job state. No "ready": ANSYS is only tried when Çöz is pressed. */
export function jobText(j: JobStatus | null, templateKey?: string): string {
  const busy = !!j && (j.state === 'ANSYS açılıyor' || j.state === 'çözülüyor');
  // a finished run of the other template says nothing about this screen
  if (!j || j.state === 'boşta' || (!busy && templateKey && j.template !== templateKey)) return 'Boşta · çözümde İTÜ VPN gerekir';
  if (j.stopping) return stopText(j);
  if (j.state === 'ANSYS açılıyor') return 'ANSYS açılıyor…';
  if (j.state === 'çözülüyor') return j.mode === 'refine' ? `Ağ sıklaştırılıyor · ${j.i}/${j.n}` : `Çözülüyor · ${j.i}/${j.n}`;
  if (j.state === 'bitti') return 'Bitti';
  if (j.state === 'durduruldu') return 'Durduruldu';
  return 'Hata';
}

/** Stop takes effect between cases; while ANSYS is still starting there is no case yet. */
export function stopText(j: JobStatus): string {
  return j.state === 'ANSYS açılıyor' ? 'Durduruluyor… (ANSYS açılınca)' : 'Durduruluyor… (bu durum bitince)';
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
    ? 'Not: Yassı numunede gerçek bir Al6061 testiyle denendi: boyun sonrası kısım testten %0,9 farkla oturdu. Yine de grafiklere bakıp sonucu kendin kontrol et.'
    : 'Not: Bu özellik henüz gerçek bir çekme testiyle doğrulanmadı. Kullanmadan önce grafiklere bakıp sonucu kendin kontrol et.';
}

export function inverseTimeText(key: string): string {
  return key === 'flat'
    ? 'Yassı numunede her deneme yaklaşık 5–10 dakika sürdüğü için yaklaşık 1–2 saat sürer.'
    : 'Yaklaşık 10–20 dakika sürer.';
}

export const solved = (rows: CaseRow[]) => rows.filter((r) => (r.status === 'tamam' || r.status === 'yakınsamadı') && Object.keys(r.outputs).length > 0);

export function heywood(dw: number): number {
  return 2 + (1 - dw) ** 3;
}

export const PICTURE_LABELS: Record<string, string> = {
  vonmises: 'von Mises gerilmesi',
  plastic: 'Plastik şekil değiştirme',
  deform: 'Yer değiştirme',
};

/** The run folder rides along so the browser never shows the previous run's image. */
export function pictureUrl(folder: string, name: string, version?: number | null): string {
  const v = version == null ? '' : `&v=${version}`; // a refine rewrites the same file: new mesh, new URL
  return `/api/run/picture/${name}?run=${encodeURIComponent(folder)}${v}`;
}

/** "Durum 2 — d=15": only the parameters that differ between the rows. */
export function caseLabel(rows: CaseRow[], i: number): string {
  const keys = Object.keys(rows[i].params).filter((k) => rows.some((r) => r.params[k] !== rows[i].params[k]));
  const bits = keys.map((k) => `${k}=${fmt(rows[i].params[k])}`);
  return `Durum ${i + 1}${bits.length ? ' — ' + bits.join(', ') : ''}`;
}

export type Origin = 'test' | 'elle';

/** Label next to a template box: where its value came from. */
export function paramBadge(origin: Origin | undefined, missing: string | undefined): { text: string; warn: boolean } | null {
  if (origin === 'elle') return { text: 'elle', warn: false };
  if (origin === 'test') return { text: 'testten', warn: false };
  if (missing) return { text: missing, warn: true };
  return null;
}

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
      const base = `Ağ: ${n(r) + 1}. adım çözülemedi, ${n(r)}. ağ kullanıldı`;
      return r.flags.includes('ağ yetersiz') && r.mesh_change_pct != null
        ? `${base} — son fark %${r.mesh_change_pct.toFixed(1)}, sınırın (%2) üstünde` : base;
    }
    if (r.flags.includes('ağ yetersiz')) return `Ağ: ${n(r)}. adımda da oturmadı`;
    if (r.mesh_change_pct == null) return `Ağ: ${r.mesh!.length} ağ çözüldü, sonuç sıfır olduğu için fark ölçülemedi`;
    return `Ağ: ${n(r)}. adımda oturdu`;
  }
  const bad = done.filter((r) => r.flags.some((f) => MESH_BAD.includes(f))).length;
  if (bad) return `Ağ: ${bad} durumda yetersiz`;
  const unmeasured = done.filter((r) => r.mesh_change_pct == null).length;
  if (unmeasured) return `Ağ: ${unmeasured} durumda fark ölçülemedi`;
  return `Ağ: ${failed ? 'çözülenlerin ' : ''}hepsi oturdu (en çok ${Math.max(...done.map(n))}. adım)`;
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
    return `Eski tahmin zaten en iyisi (testle fark %${one(s.old_pct)}); değiştirmeye gerek yok.`;
  if (b.worse && s.old_pct != null)
    return `! Bulunan eğri eski tahminden iyi değil (fark %${one(b.pct)}, eskisi %${one(s.old_pct)}); eski tahmin kalıyor.`;
  if (s.state === 'durduruldu') return `Durduruldu: ${s.i} denemede en iyi fark %${one(b.pct)}.`;
  const edge = b.edge ? ' Ayar ucuna dayandı: formül bu teste yetmeyebilir.' : '';
  if (!b.settled) return `! Oturmadı — en iyi fark %${one(b.pct)} (sınır %2).${edge}`;
  const old = s.old_pct != null ? ` (eski tahminle %${one(s.old_pct)})` : '';
  return `✔ ${s.i} denemede oturdu: tepeden sonra testle ortalama fark %${one(b.pct)}${old}.${edge}`;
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
  if (seconds < 60) return "1 dk'dan az";
  const m = Math.ceil(seconds / 60);
  if (m < 60) return `${m}–${2 * m} dk`;
  const h = Math.ceil(seconds / 3600);
  return `${h}–${2 * h} sa`;
}

const pct1 = (v: number | null) => (v == null ? '—' : v.toFixed(1));

export const LOCAL_LABELS: Record<string, string> = { seqv_max: 'en yüksek gerilme', epeq_max: 'en büyük plastik gerinim' };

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
    .map((k) => `${LOCAL_LABELS[k]} (%${pct1(lastChange(row.mesh, k))})`);
  const mainMoves = un.some((k) => !(k in LOCAL_LABELS));
  const what = locals.length ? `${place} ${locals.join(' ve ')}` : '';
  const tail = `hâlâ değişiyor (sınır %2). Bu ${un.length > 1 ? 'sayılara' : 'sayıya'} henüz güvenme.`;
  if (mainMoves) {
    const main = `kuvvet (%${pct1(lastChange(row.mesh, null))})`;
    return `⚠ ${n}. ağda ${what ? `${main} ve ${what}` : main} ${tail}`;
  }
  return `⚠ Kuvvet ${n}. ağda oturdu, ama ${what} ${tail}`;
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
  return lo >= 60 ? `tahmini süre ${Math.round(lo / 60)}–${Math.round(hi / 60)} sa` : `tahmini süre ${lo}–${hi} dk`;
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
  return { row: rows[i], prefix: rows.length > 1 ? `Durum ${i + 1} (testle aynı ölçü): ` : '' };
}
