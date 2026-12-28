import * as api from './api';
import type { CaseCount, CaseRow, ErrorField, JobStatus, LoadInfo, MaterialInfo, Notch, PerTemplate, Sweep, TemplateInfo, TemplateKey, TestCurve } from './api';
import { isTensile, paramBadge, type Origin } from './view';
import { saveStep, type Step } from './theme';
import { readKept, tabStore, writeKept, type Frac, type Typed } from './typed';
import { Look } from './resultView.svelte';
import { material as malzeme } from '../material/lib/store.svelte';
import type { KV } from '../material/lib/works';

export const POLL_MS = 500;
export const DEBOUNCE_MS = 250;
export const MAX_SWEPT = 2;

/** The screens of Simülasyon: choose a specimen, set its sizes, look at the result. */
export type View = 'pick' | 'sizes' | 'result';
/** A row of the side panel that is open over the sizes or the result. */
export type PageKey = 'more' | 'compare' | 'crack' | 'sweep' | 'mesh' | 'table' | 'inverse';

export interface CmpInputs { files: LoadInfo[]; x_col: string; y_col: string; notch: Notch }
const EMPTY_NOTCH: Notch = { D: null, d: null, r: null, Le: null };
/** template boxes filled by the material; the comparison card fills the notched template */
const MATERIAL_KEYS = ['plate', 'tensile', 'flat'];
const COMPARE_KEYS = ['notched'];
const sweepText = (s: Sweep) => JSON.stringify(Object.keys(s).sort().map((k) => [k, ...s[k]]));
const sameFrac = (a: Frac, b: Frac) => a.mode === b.mode && a.eps === b.eps;
const FOUND_CURVE_LOST = 'Bulunan eğri artık kullanılmıyor: malzeme başka bir sekmede değişmiş ya da SimLink yeniden başlamış. Şimdi Malzeme adımındaki eğri yüklü; onunla çözmek istersen yeniden bas.';

function toError(e: unknown): ErrorField {
  if (e instanceof api.ApiError) return { message: e.message, field: e.field };
  return { message: e instanceof Error ? e.message : 'Beklenmeyen hata.', field: 'genel' };
}

export class AppState {
  templates = $state<TemplateInfo[]>([]);
  templateKey = $state<TemplateKey>('plate');
  /** the shape the "Çekme numunesi" tab solves: follows the test's shape, can be changed on its own */
  tensileKey = $state<'tensile' | 'flat'>('tensile');
  /** per template, so switching back keeps what was typed */
  bases = $state<Record<string, Record<string, number>>>({});
  /** per template too */
  sweeps = $state<Record<string, Sweep>>({});
  count = $state<CaseCount | null>(null);

  /** the server's material: always what the Malzeme step shows */
  #material = $state<MaterialInfo | null>(null);
  get material(): MaterialInfo | null { return this.#material; }
  set material(m) {
    this.#material = m;
    if (m) this.#openedWith ??= m.digest ?? null;
  }
  /** the material there was when the old run on screen was opened; '': none; null: it was only on its way */
  #openedWith = $state<string | null>(null);
  /** why there is no material although Malzeme has something (the server refused it) */
  fitError = $state<string | null>(null);
  /** the body "Simülasyona geç →" was last pressed for */
  #askedKey = $state<string | null>(null);
  /** per template: boxes filled from the test ('test') or changed by the user ('elle') */
  origins = $state<PerTemplate<Origin>>({});
  /** per template: specimen boxes the test could not fill, with the reason */
  missing = $state<PerTemplate<string>>({});

  /** Test karşılaştırması (notched) */
  cmp = $state<CmpInputs>({ files: [], x_col: '', y_col: '', notch: { ...EMPTY_NOTCH } });
  cmpCurves = $state<TestCurve[]>([]);

  job = $state<JobStatus | null>(null);
  /** Çatlak başlangıcı: shared by the templates, so a limit found on one specimen is used on another */
  #frac = $state<Frac>({ mode: 'off', eps: null });
  /** the Geçmiş drawer */
  historyOpen = $state(false);
  /** what went wrong with a button of the drawer: said there, the panel is behind it */
  historyError = $state<string | null>(null);
  /** Which screen is open: Malzeme (MaterialFit) or Simülasyon. Both stay mounted, so a switch loses nothing. */
  step = $state<Step>('mat');
  /** set with `show`, which also closes the page */
  view = $state<View>('pick');
  page = $state<PageKey | null>(null);
  /** the server has said what it holds, so the first screen of Simülasyon is settled */
  started = $state(false);
  runs = $state<api.RunInfo[]>([]);
  /** the list has arrived once: an empty one is really empty */
  listed = $state(false);
  #typed = $state<Typed | null>(null);
  /** another run's curves drawn grey on the chart (Karşılaştır) */
  overlay = $state<(api.RunCurves & { folder: string }) | null>(null);
  /** what the result shows: the case, its colours and the point on its curve */
  readonly look = new Look(this);
  /** ters çözüm (tensile tab) */
  calib = $state<api.CalibStatus | null>(null);
  /** the curve of the ters çözüm on the card is in use; see foundCurve for the material itself */
  calibApplied = $state(false);
  error = $state<ErrorField | null>(null);

  #poll: ReturnType<typeof setTimeout> | null = null;
  #calibPoll: ReturnType<typeof setTimeout> | null = null;
  #countTimer: ReturnType<typeof setTimeout> | null = null;
  /** the Malzeme body the server's material answers to; null: none, or a request is on its way */
  #fitSettled = $state<string | null>(null);
  /** the material that came from Malzeme */
  #fitId = $state<string | null>(null);
  /** what the material last gave the boxes, as text; kept over a reload */
  #filled: string | null = null;
  /** the page was loaded again with an old run open, and the material has not come back yet */
  #reloaded = false;
  #fitRun: Promise<boolean> | null = null; // one fit request at a time
  /** the other request that writes the server's material (found curve): a fit is sent after it */
  #otherWrite: Promise<unknown> | null = null;
  /** the body being sent only because the server lost it: the boxes already follow it */
  #resentKey: string | null = null;
  /** a run or a ters çözüm is being started: a second press does nothing */
  #starting = false;
  #countSeq = 0;
  /** test file and shape the model shape last followed */
  #testShape = '';
  #cmpTimer: ReturnType<typeof setTimeout> | null = null;
  #cmpSeq = 0;
  /** the run whose curves are on their way (Karşılaştır); a later press or an opened run takes its place */
  #comparing: api.RunInfo | null = null;
  /** goes up with every run that is asked for: an opened run that comes after a newer choice is dropped */
  #asked = 0;
  /** Aç is on its way: what is asked for after it waits, so the server ends with the same run as the page */
  #opening: Promise<unknown> | null = null;
  /** Son çözüme dön is on its way: a second press does nothing */
  #returning = false;
  /** the screen the result was opened from */
  #cameFrom: View = 'sizes';
  /** the template came from the server's last run and the user has not been on Simülasyon since */
  #unseen = false;
  /** a run ended while a page of the sizes was open: closing the page leads to the result */
  #finished = $state(false);
  /** a run failed while the open page was open: the page says so until it is closed or a new run starts */
  failedHere = $state(false);
  /** where the typed values wait for a reload */
  readonly #kv: KV | null;

  constructor(kv: KV | null = tabStore()) { this.#kv = kv; }

  get template(): TemplateInfo | undefined { return this.templates.find((t) => t.key === this.templateKey); }
  get modelShape(): 'round' | 'flat' { return this.tensileKey === 'flat' ? 'flat' : 'round'; }
  get base(): Record<string, number> { return this.bases[this.templateKey] ?? {}; }
  get sweep(): Sweep { return this.sweeps[this.templateKey] ?? {}; }
  set sweep(s: Sweep) {
    this.sweeps[this.templateKey] = s;
    this.#testGiven();
  }
  get frac() { return this.#frac; }
  set frac(f) {
    if (this.#typed?.frac && f.eps !== this.#frac.eps) this.#typed.frac.edited = true;
    this.#frac = f;
    if (this.error?.field === 'fracture') this.error = null; // it was about the older settings
  }
  /** "Testten bul" complained about a missing test or a sweep, and that has changed: the next Çöz says what is still wrong. */
  #testGiven(): void {
    if (this.error?.field === 'fracture' && this.#frac.mode === 'test') this.error = null;
  }
  /** the cases of the run on the server, if it was solved with the specimen on screen */
  get rows(): CaseRow[] { return this.job && this.job.template === this.templateKey ? this.job.rows : []; }
  get hasOverlay(): boolean { return this.overlay?.template === this.templateKey && this.overlay.curves.length > 0; }
  /** The boxes still say what the run on screen was solved with: its result belongs to them. */
  get inputsMatch(): boolean {
    const job = this.job, rows = this.rows;
    if (!job || !rows.length) return false;
    const same = (a: Record<string, number>, b: Record<string, number>) => Object.keys(a).every((k) => a[k] === b[k]);
    const asked = job.inputs, now = this.req();
    // an old run does not say which material it had; the plate's is in its sizes
    if (!asked) return this.templateKey === 'plate' && rows.length === 1 && !Object.keys(now.sweep).length && same(rows[0].params, now.base);
    const limit = (f?: { mode: string; eps_f?: number | null } | null) => (f ? `${f.mode} ${f.mode === 'manual' ? f.eps_f : ''}` : '');
    return same(asked.base, now.base) && sweepText(asked.sweep) === sweepText(now.sweep) && limit(asked.fracture) === limit(now.fracture)
      && (this.templateKey === 'plate' || asked.material === (this.material?.digest ?? null))
      && (this.templateKey !== 'notched' || JSON.stringify(job.test_curves ?? []) === JSON.stringify(this.cmpCurves));
  }
  /** The result on screen is known to be of other sizes or of another material than there are now. The crack limit and
   *  the comparison tests are neither; an opened run is not outdated by having had another material, only by a change. */
  get outdated(): boolean {
    const job = this.job, rows = this.rows;
    if (!job || !rows.length) return false;
    const asked = job.inputs, now = this.req();
    const moved = (was: Record<string, number>) => Object.keys(was).some((k) => was[k] !== now.base[k]);
    // a run from before `inputs` was kept only knows the sizes of its cases
    if (!asked) return rows.length === 1 && (moved(rows[0].params) || Object.keys(now.sweep).length > 0);
    if (moved(asked.base) || sweepText(asked.sweep) !== sweepText(now.sweep)) return true;
    const digest = this.material?.digest;
    if (this.templateKey === 'plate' || !asked.material || !digest || digest === asked.material) return false;
    return !job.old || (this.#openedWith !== null && this.#openedWith !== digest);
  }
  /** "Sonuç ›" on the sizes */
  get offersResult(): boolean { return this.inputsMatch || (this.hasOverlay && !this.rows.length); }
  get busy(): boolean { return !!this.job && api.BUSY_STATES.includes(this.job.state); }
  get calibBusy(): boolean { return !!this.calib && api.BUSY_STATES.includes(this.calib.state); }

  async init() {
    try {
      this.templates = await api.templates();
      this.selectTemplate(this.templateKey);
      // a material handed over before the templates arrived still has to fill their boxes
      if (this.material) this.applyFills(this.material.fills, this.material.missing, MATERIAL_KEYS);
      void this.applyCompare(); // after a reload the card is empty: the server must forget older test curves
    } catch (e) {
      this.error = toError(e);
    }
    await this.refreshJob();
    this.#restoreTyped();
    // after a reload "Çekme numunesi" opens the shape whose results the server still has
    if (this.job && isTensile(this.job.template)) this.tensileKey = this.job.template;
    if (this.view === 'pick' && this.template && this.job?.template && (this.busy || this.job.rows.length)) {
      this.#unseen = this.step === 'mat';
      this.selectTemplate(this.job.template as TemplateKey);
      this.show(this.rows.length ? 'result' : 'sizes');
    }
    this.started = true;
    await this.refreshCalib();
  }

  setStep(s: Step): void {
    if (this.step === s) return;
    this.step = s;
    this.historyOpen = false;
    this.#unseen = false;
    void saveStep(s);
  }

  show(view: View): void {
    if (view === 'result' && this.view !== 'result') this.#cameFrom = this.view;
    this.view = view;
    this.page = null;
    this.#finished = this.failedHere = false;
  }

  /** The result of the run on the server, on its own specimen. */
  showResult(): void {
    const key = this.job?.template;
    if (!key || !this.job?.rows.length) return;
    if (isTensile(key)) this.tensileKey = key;
    this.selectTemplate(key as TemplateKey);
    this.show('result');
    this.historyOpen = false;
  }
  /** The result is never empty: without a case or a curve to look at, the sizes. */
  #leaveEmpty(to: View = 'sizes'): void {
    if (this.view === 'result' && !this.rows.length && !this.hasOverlay) this.show(to);
  }

  openPage(page: PageKey): void { this.page = page; }
  closePage(): void { if (this.page) this.show(this.backTo); }
  /** where closing the page leads: the screen it was opened from, or the result of a run that ended meanwhile */
  get backTo(): View { return this.#finished ? 'result' : this.view; }

  /** Escape: one step back. False: nothing to go back to. */
  back(): boolean {
    if (this.historyOpen) this.closeHistory();
    else if (this.page) this.closePage();
    else if (this.view === 'result') this.show('sizes');
    else if (this.view === 'sizes') this.show('pick');
    else return false;
    return true;
  }

  /** "Simülasyona geç →": the last used of Çekme / Çentikli stays; after Delikli plaka, Çekme. */
  fromMalzeme(): void {
    if (this.templateKey === 'plate' || this.#unseen) this.selectTemplate(this.tensileKey);
    this.show('sizes');
    this.setStep('sim');
  }

  /** The sizes a template would be solved with now, also of one that was never opened. */
  sizesOf(key: TemplateKey): Record<string, number> {
    return { ...this.#defaults(key), ...this.bases[key] };
  }

  /** Results stay as they are; another template on screen means its sizes come first. */
  selectTemplate(key: TemplateKey) {
    if (key !== this.templateKey && this.view !== 'pick') this.show('sizes');
    if (key !== this.templateKey) this.count = null; // it was about the other sizes
    this.templateKey = key;
    const t = this.template;
    if (t && !this.bases[key]) this.bases[key] = Object.fromEntries(t.params.map((p) => [p.name, p.default]));
    this.error = null;
    this.scheduleCount();
  }

  /** Model shape only: the test's shape (spec.shape) stays as it is, so the material is untouched. */
  setModelShape(shape: 'round' | 'flat') {
    this.tensileKey = shape === 'flat' ? 'flat' : 'tensile';
    if (isTensile(this.templateKey) && this.templateKey !== this.tensileKey) this.selectTemplate(this.tensileKey);
  }

  setParam(name: string, v: number | null) {
    if (v === null) return;
    this.bases[this.templateKey] = { ...this.base, [name]: v };
    this.origins[this.templateKey] = { ...(this.origins[this.templateKey] ?? {}), [name]: 'elle' };
    this.scheduleCount();
  }

  #defaults(key: string): Record<string, number> {
    const t = this.templates.find((x) => x.key === key);
    return t ? Object.fromEntries(t.params.map((p) => [p.name, p.default])) : {};
  }

  /** Put the values into the boxes of the given templates (default: all), except those the user changed. */
  /** `keepRun`: the boxes of an opened run have been filled with these before, and the run came after them */
  applyFills(fills: PerTemplate<number>, missing: PerTemplate<string>, keys?: string[], keepRun = false) {
    for (const t of this.templates) {
      const key = t.key;
      if (keys && !keys.includes(key)) continue;
      const defaults = this.#defaults(key);
      const fill = (boxes: { base: Record<string, number>; origins: Record<string, Origin> }) => {
        const own = { ...boxes.origins }, base = { ...boxes.base };
        for (const [name, o] of Object.entries(own)) {
          if (o !== 'test' && o !== 'malzeme') continue; // a saved run's value stays until the test brings its own
          delete own[name];
          base[name] = defaults[name]; // a dropped test value must not linger under a "varsayılan" label
        }
        for (const [name, v] of Object.entries(fills[key] ?? {})) {
          if (own[name] === 'elle' || (keepRun && own[name] === 'run')) continue;
          base[name] = v;
          own[name] = key === 'plate' ? 'malzeme' : 'test'; // the plate only takes E and ν, which may have been typed
        }
        return { base, origins: own };
      };
      const now = fill({ base: this.bases[key] ?? defaults, origins: this.origins[key] ?? {} });
      this.bases[key] = now.base;
      this.origins[key] = now.origins;
      const typed = this.#typed?.boxes[key];
      if (typed) Object.assign(typed, fill(typed)); // they come back with the material there is then
      this.missing[key] = { ...(missing[key] ?? {}) };
    }
    this.scheduleCount();
  }

  /** box -> where its value came from, for inputs.json */
  sources(): Record<string, string> {
    const key = this.templateKey;
    const out: Record<string, string> = {};
    for (const p of this.template?.params ?? []) {
      if (this.sentSweep()[p.name]) { out[p.name] = 'tarama'; continue; }
      out[p.name] = paramBadge(this.origins[key]?.[p.name], this.missing[key]?.[p.name])?.text ?? 'varsayılan';
    }
    return out;
  }

  toggleSweep(name: string) {
    const s = { ...this.sweep };
    if (s[name]) delete s[name];
    else if (Object.keys(s).length < MAX_SWEPT) {
      const d = this.base[name] ?? 1;
      s[name] = [d / 2, d * 2, 5];
    }
    this.sweep = s;
    this.scheduleCount();
  }

  setSweep(name: string, idx: 0 | 1 | 2, v: number | null) {
    if (v === null || !this.sweep[name]) return;
    const r = [...this.sweep[name]] as [number, number, number];
    r[idx] = idx === 2 ? Math.round(v) : v;
    const kept = this.#typed?.boxes[this.templateKey];
    if (kept) kept.swept = true;
    this.sweep = { ...this.sweep, [name]: r };
    this.scheduleCount();
  }

  sentSweep(): Sweep {
    return this.sweep;
  }

  req(): api.StudyReq {
    return { template: this.templateKey, base: { ...this.base }, sweep: { ...this.sweep },
      sources: this.sources(),
      fracture: this.templateKey === 'plate' || this.frac.mode === 'off' ? null : { mode: this.frac.mode, eps_f: this.frac.eps } };
  }

  scheduleCount() {
    if (this.#countTimer) clearTimeout(this.#countTimer);
    const seq = ++this.#countSeq; // an older answer comes too late
    this.#countTimer = setTimeout(async () => {
      try {
        const count = await api.countCases(this.req());
        if (seq !== this.#countSeq) return;
        this.count = count;
        if (this.error?.field === 'sweep') this.error = null;
      } catch (e) {
        if (seq !== this.#countSeq) return;
        this.count = null;
        this.error = toError(e);
      }
    }, DEBOUNCE_MS);
  }

  // ---------------------------------------------------------------- material from the Malzeme step
  /** What the Malzeme step shows, as the body of /api/material/fit; null: nothing usable there. */
  fitBody(): api.FitReq | null {
    const table = malzeme.table;
    if (table) {
      if (malzeme.tableE === null) return null;
      return { table: { file_id: table.file_id, E: malzeme.tableE * 1000, nu: malzeme.inputs.nu }, specimen: malzeme.specimenBody() };
    }
    if (!malzeme.result || malzeme.stale) return null;
    const average = malzeme.averageBody();
    if (average) return { average, specimen: malzeme.specimenBody() };
    const single = malzeme.requestBody();
    return single ? { single, specimen: malzeme.specimenBody() } : null;
  }

  /**
   * The server's material is not (yet) what Malzeme shows. Çöz waits and the summary is dimmed, so the numbers
   * on screen, the material on the server and what Çöz solves are always the same material.
   */
  get fitPending(): boolean {
    if (!malzeme.hasWork || malzeme.stale) return false;
    if (malzeme.pending) return true;
    const body = this.fitBody();
    return !!body && JSON.stringify(body) !== this.#fitSettled;
  }

  /** The refusal as the Malzeme step shows it: only for what the button was pressed for. */
  get buttonError(): string | null {
    return this.#askedKey !== null && this.#askedKey === this.#fitSettled ? this.fitError : null;
  }

  /** The material is a curve found by a ters çözüm, not Malzeme's own; also while a further ters çözüm starts from it. */
  get foundCurve(): boolean { return !!this.material && this.material.id !== this.#fitId; }

  /** Something is loaded in Malzeme, but a value there (a fixed E, a table's E) was refused: no material. */
  get malzemeRefused(): boolean {
    return malzeme.hasWork && !this.material && (malzeme.error !== null || this.fitError !== null);
  }

  /** Changes whenever followMalzeme has something to look at. */
  get fitSignal(): string {
    return JSON.stringify([malzeme.hasWork, malzeme.pending, this.fitBody()]);
  }

  /**
   * "Simülasyona geç →": waits until the simulation material is what Malzeme shows. Returns false (and says why)
   * if there is nothing to hand over or the server refuses it.
   */
  async useFitMaterial(): Promise<boolean> {
    if (!malzeme.pending && !this.fitBody()) return false;
    // the button sends again, except where that would undo a found curve
    if (!this.foundCurve) this.#fitSettled = null;
    const ok = await this.#pump();
    this.#askedKey = this.#fitSettled;
    return ok;
  }

  /** The simulation follows Malzeme, once Malzeme has its own answer. */
  followMalzeme(): void {
    if (malzeme.pending) return; // Malzeme debounces and recalculates first
    if (this.fitBody()) { void this.#pump(); return; }
    // nothing usable there (emptied, failed, E missing): no material, and Çöz waits for one
    this.#fitSettled = null;
    this.fitError = null;
    if (!this.material) return;
    this.material = null;
    this.calibApplied = false;
    this.#filled = null;
    this.applyFills({}, {}, MATERIAL_KEYS);
  }

  /** The material fills the boxes; after a reload the same material only comes back, and an old run keeps its sizes. */
  #materialFills(info: Pick<api.FitInfo, 'fills' | 'missing'>): void {
    const filled = JSON.stringify(info.fills);
    this.applyFills(info.fills, info.missing, MATERIAL_KEYS, this.#reloaded && filled === this.#filled);
    this.#filled = filled;
    this.#reloaded = false;
  }

  #pump(): Promise<boolean> {
    this.#fitRun ??= this.#sendLatest().finally(() => { this.#fitRun = null; });
    return this.#fitRun;
  }

  /** Sends until the server holds what Malzeme shows now; an outdated answer is dropped. */
  async #sendLatest(): Promise<boolean> {
    for (;;) {
      if (this.#otherWrite) await this.#otherWrite.catch(() => {});
      // never send before Malzeme's own analysis has answered
      while (malzeme.pending) await new Promise((r) => setTimeout(r, 50));
      const body = this.fitBody();
      if (!body) return false;
      const key = JSON.stringify(body);
      if (key === this.#fitSettled) return !!this.material;
      this.#fitSettled = null;
      let info: api.FitInfo | null = null;
      let failed = '';
      try {
        info = await api.fitMaterial(body);
      } catch (e) {
        failed = toError(e).message;
      }
      const now = this.fitBody();
      if (!now || JSON.stringify(now) !== key) continue;
      this.#fitSettled = key;
      this.#fitId = info?.id ?? null;
      this.material = info;
      if (info) this.#testGiven();
      this.fitError = info ? null : failed;
      this.calibApplied = false; // a rebuilt material drops the found tail
      if (!info) {
        this.applyFills({}, {}, MATERIAL_KEYS);
        return false;
      }
      void this.refreshCalib();
      if (key === this.#resentKey) return true;
      this.#followShape(body);
      this.#materialFills(info);
      return true;
    }
  }

  /**
   * Starts a run or a ters çözüm with the material this page shows. The server holds one material for every page: if
   * another tab or a restart changed it, the material is sent again and the start repeated once. Not where a found
   * curve was in use: the material would silently become the plain one, so the user decides.
   */
  async #startWith<T>(field: string, start: (material_id?: string) => Promise<T>): Promise<T | null> {
    if (this.#starting) return null;
    this.#starting = true;
    /** the refusal, to be shown where the button is */
    const refused = (e: unknown) =>
      e instanceof api.ApiError && e.field === api.OTHER_MATERIAL ? new api.ApiError(e.message, field, e.status) : null;
    try {
      if (this.#otherWrite) await this.#otherWrite.catch(() => {}); // a found curve on its way becomes the material
      // the server still has the older material, or Malzeme was emptied meanwhile (no id: the server would use any)
      if (this.fitPending || !this.material) return null;
      const id = this.material.id, key = this.#fitSettled, found = this.foundCurve;
      try {
        return await start(id);
      } catch (e) {
        const refusal = refused(e);
        if (!refusal) throw e;
        if (this.#otherWrite) await this.#otherWrite.catch(() => {});
        if (this.material?.id !== id || this.#fitSettled !== key) throw refusal; // changed on this page meanwhile
        this.#resentKey = key;
        this.#fitSettled = null;
        const back = await this.#pump().finally(() => { this.#resentKey = null; });
        if (!back || this.#fitSettled !== key) throw refusal;
        if (found) throw new api.ApiError(FOUND_CURVE_LOST, field, refusal.status);
        return await start(this.material?.id).catch((again) => { throw refused(again) ?? again; });
      }
    } finally {
      this.#starting = false;
    }
  }

  /** The model takes the test's shape when the test or its shape changes; the model toggle alone stays. */
  #followShape(body: api.FitReq): void {
    const shape = body.specimen?.shape;
    if (!shape) return; // an average of different shapes
    const key = `${malzeme.table?.file_id ?? malzeme.file?.file_id}:${shape}`;
    if (key === this.#testShape) return;
    const first = this.#testShape === '';
    this.#testShape = key;
    // after a reload the tab keeps the shape whose results the server still has
    if (first && malzeme.restored && isTensile(this.job?.template)) return;
    this.setModelShape(shape);
  }

  // ---------------------------------------------------------------- comparison test (notched)
  async addCompareFile(f: File) {
    try {
      const info = await api.loadFile(f);
      const first = this.cmp.files.length === 0;
      const [xi, yi] = info.guess;
      this.cmp = { ...this.cmp, files: [...this.cmp.files, info],
        x_col: first ? info.columns[xi] ?? '' : this.cmp.x_col, y_col: first ? info.columns[yi] ?? '' : this.cmp.y_col };
    } catch (e) {
      this.error = { message: `${f.name}: ${toError(e).message}`, field: 'compare' };
      return;
    }
    await this.applyCompare();
  }

  removeCompareFile(i: number) {
    const files = this.cmp.files.filter((_, j) => j !== i), first = files[0];
    /** the columns of the file that went mean nothing in another layout */
    const col = (now: string, k: 0 | 1) => (!first || first.columns.includes(now) ? now : first.columns[first.guess[k]] ?? '');
    this.cmp = { ...this.cmp, files, x_col: col(this.cmp.x_col, 0), y_col: col(this.cmp.y_col, 1) };
    this.#scheduleCompare();
  }

  setCmp(k: 'x_col' | 'y_col', v: string) {
    this.cmp = { ...this.cmp, [k]: v };
    this.#scheduleCompare();
  }

  setNotch<K extends keyof Notch>(k: K, v: Notch[K]) {
    this.cmp = { ...this.cmp, notch: { ...this.cmp.notch, [k]: v } };
    this.#scheduleCompare();
  }

  #scheduleCompare() {
    if (this.#cmpTimer) clearTimeout(this.#cmpTimer);
    this.#cmpTimer = setTimeout(() => this.applyCompare(), DEBOUNCE_MS);
  }

  async applyCompare() {
    const c = this.cmp;
    const seq = ++this.#cmpSeq;
    try {
      const info = await api.setCompare({ files: c.files.map((f) => f.file_id), x_col: c.x_col, y_col: c.y_col, notch: { ...c.notch } });
      if (seq !== this.#cmpSeq) return;
      this.cmpCurves = info.curves;
      this.applyFills(info.fills, info.missing, COMPARE_KEYS);
      if (this.error?.field === 'compare') this.error = null;
      if (c.files.length) this.#testGiven();
    } catch (e) {
      if (seq !== this.#cmpSeq) return;
      this.cmpCurves = [];
      this.applyFills({}, {}, COMPARE_KEYS);
      this.error = toError(e);
    }
  }

  // ---------------------------------------------------------------- run
  async runStudy() {
    if (this.fitPending) return; // the server still has the older material
    this.error = null;
    this.failedHere = false;
    const req = this.req();
    this.#asked++;
    try {
      if (this.#opening) await this.#opening;
      const job = req.template === 'plate' ? await this.#once(() => api.startRun(req))
        : await this.#startWith('run', (material_id) => api.startRun({ ...req, material_id }));
      if (!job) return;
      this.job = job;
      this.#solved(req);
      this.#schedulePoll();
    } catch (e) {
      this.error = toError(e);
    }
  }

  /** A second press while it starts does nothing. */
  async #once<T>(start: () => Promise<T>): Promise<T | null> {
    if (this.#starting) return null;
    this.#starting = true;
    try { return await start(); } finally { this.#starting = false; }
  }

  /** "Ağı bir adım daha sıklaştır": one finer mesh for the last run's unsettled cases. */
  async refineMesh() {
    this.error = null;
    try {
      const job = await this.#once(() => api.refineRun());
      if (!job) return;
      this.job = job;
      this.#schedulePoll();
    } catch (e) {
      this.error = toError(e);
    }
  }

  // ---------------------------------------------------------------- Geçmiş
  async openHistory() {
    this.historyOpen = true;
    this.historyError = null;
    await this.loadRuns();
  }
  closeHistory(): void { this.historyOpen = false; }

  async loadRuns() {
    try {
      this.runs = await api.listRuns();
      this.listed = true;
    } catch (e) {
      this.historyError = toError(e).message;
    }
  }

  /** A button of the drawer failed: said there, or on the screen if the drawer was closed meanwhile. */
  #historyFailed(message: string): void {
    if (this.historyOpen) { this.historyError = message; return; }
    // the specimens and a page of the sizes have no line for errors of a run
    const bare = this.view === 'pick' || (this.view === 'sizes' && !!this.page && !this.busy);
    this.error = { message, field: bare ? 'genel' : 'run' };
  }

  /** What the user changed since the old run was opened takes the place of what was kept. */
  #keepEdits(): void {
    const typed = this.#typed;
    if (!typed) return;
    for (const [key, kept] of Object.entries(typed.boxes)) {
      for (const [name, v] of Object.entries(this.bases[key] ?? {})) {
        // a value that a test or the material brought is no edit: the kept boxes got it too
        if (this.origins[key]?.[name] !== 'elle') continue;
        kept.base[name] = v;
        kept.origins[name] = 'elle';
      }
      const sweep = this.sweeps[key] ?? {};
      if (kept.swept || sweepText(sweep) !== sweepText(kept.put.sweep)) kept.sweep = { ...sweep };
    }
    if (typed.frac && (typed.frac.edited || !sameFrac(this.frac, typed.frac.put))) typed.frac.kept = { ...this.frac };
  }

  /** The view of the old run ends: the boxes say again what was typed. */
  #typedBack(): void {
    this.#keepEdits();
    const typed = this.#typed;
    this.#typed = null;
    if (!typed) return;
    for (const [key, kept] of Object.entries(typed.boxes)) {
      this.bases[key] = kept.base;
      this.origins[key] = kept.origins;
      this.sweeps[key] = kept.sweep;
    }
    if (typed.frac && !sameFrac(this.frac, typed.frac.kept)) this.frac = typed.frac.kept;
    this.scheduleCount();
  }

  /** The page goes away, perhaps to be loaded again: everything in the boxes is kept for that, if any of it is the user's. */
  saveTyped(): void {
    if (!this.started || !this.job || !this.templates.length) return; // what was kept has not been looked at yet
    const typed = this.job.old && this.job.folder ? this.#typed : null;
    const own = Object.values(this.origins).some((o) => Object.values(o).some((x) => x === 'elle' || x === 'run'))
      || Object.values(this.sweeps).some((s) => Object.keys(s).length > 0) || this.frac.mode !== 'off' || this.frac.eps !== null;
    writeKept(this.#kv, typed || own ? { run: typed && { folder: this.job.folder!, typed, material: this.#openedWith },
      filled: this.#filled, bases: this.bases, origins: this.origins, sweeps: this.sweeps, frac: this.frac } : null);
  }

  /** After a reload: the boxes as they were. Those of an old run only if the server still shows it. */
  #restoreTyped(): void {
    if (!this.job || !this.templates.length) return;
    const kept = readKept(this.#kv, Object.fromEntries(this.templates.map((t) => [t.key, t.params.map((p) => p.name)])));
    if (!kept || (kept.run && (!this.job.old || kept.run.folder !== this.job.folder))) {
      writeKept(this.#kv, null);
      return;
    }
    if (kept.run) {
      this.#typed = kept.run.typed;
      this.#openedWith = kept.run.material ?? this.material?.digest ?? null;
    }
    this.bases = { ...this.bases, ...kept.bases };
    this.origins = kept.origins;
    this.sweeps = kept.sweeps;
    this.#frac = kept.frac;
    // values of a test are not kept: they come from the material and the tests there are now
    this.applyFills({}, {}, MATERIAL_KEYS);
    this.#filled = kept.filled;
    this.#reloaded = true;
    if (this.material) this.#materialFills(this.material);
    this.applyFills({}, {}, COMPARE_KEYS);
  }

  /** A new run ends that view as well. What it was solved with stays in the boxes; the plate has no crack limit. */
  #solved({ template, fracture }: api.StudyReq): void {
    const typed = this.#typed;
    if (!typed) return;
    delete typed.boxes[template];
    if (template !== 'plate') {
      const f = typed.frac;
      // solved without a limit: it stays off, but the typed number goes back into its box
      if (f && !fracture && this.frac.mode === 'off' && this.frac.eps === f.put.eps) this.frac = { mode: 'off', eps: f.kept.eps };
      delete typed.frac;
    }
    this.#typedBack();
  }

  /** Aç: the old run's results come on screen; its sizes fill the boxes. The material stays. True: it is open. */
  async openRun(run: api.RunInfo): Promise<boolean> {
    this.historyError = null;
    const asked = ++this.#asked, earlier = this.#opening;
    let mine: Promise<unknown> | null = null;
    try {
      const answer = earlier ? earlier.then(() => (asked === this.#asked ? api.openRun(run.folder) : null)) : api.openRun(run.folder);
      this.#opening = mine = answer.catch(() => {});
      const job = await answer;
      if (!job || asked !== this.#asked) return false;
      return this.#opened(run, job);
    } catch (e) {
      if (asked === this.#asked) this.#historyFailed(toError(e).message);
      return false;
    } finally {
      if (this.#opening === mine) this.#opening = null;
    }
  }
  #opened(run: api.RunInfo, job: api.JobStatus): boolean {
    const before = this.job;
    this.job = job;
    this.#openedWith = this.material?.digest ?? (malzeme.hasWork ? null : '');
    const key = run.template as TemplateKey; // a part has a store of its own
    this.#typed ??= { boxes: {}, key: this.templateKey, solved: !!before?.old || !!before?.template };
    this.#keepEdits(); // since the old run before this one
    const kept = this.#typed.boxes[key] ??= { base: this.sizesOf(key), origins: { ...this.origins[key] }, sweep: { ...this.sweeps[key] },
      put: { base: {}, sweep: {} } };
    if (isTensile(key)) this.tensileKey = key;
    this.selectTemplate(key);
    // a run from before `inputs` was kept only knows its cases
    const asked = this.job.inputs, first = asked?.base ?? this.job.rows[0]?.params;
    if (first) {
      this.bases[key] = { ...this.base, ...first };
      this.origins[key] = Object.fromEntries(Object.keys(first).map((k) => [k, 'run' as Origin]));
    }
    this.sweeps[key] = { ...asked?.sweep };
    kept.put = { base: { ...first }, sweep: { ...asked?.sweep } };
    kept.swept = false;
    if (asked && key !== 'plate') {
      const put: Frac = { mode: (asked.fracture?.mode ?? 'off') as Frac['mode'], eps: asked.fracture?.eps_f ?? null };
      const mine = this.#typed.frac?.kept ?? { ...this.frac };
      this.frac = { ...put };
      this.#typed.frac = { kept: mine, put };
    }
    // a run is not compared with itself, nor with one of another specimen
    const apart = (r: { template: string; folder: string } | null) => !!r && (r.template !== key || r.folder === run.folder);
    if (apart(this.overlay)) this.overlay = null;
    if (apart(this.#comparing)) this.#comparing = null;
    this.show(this.rows.length ? 'result' : 'sizes');
    if (!this.rows.length && !this.job.error) this.error = { message: 'Bu çalışmada kayıtlı sonuç yok.', field: 'run' };
    this.historyOpen = false;
    this.scheduleCount();
    return true;
  }

  /** An old run is open and nothing was solved before it: the way back leads to the typed values. */
  get backToTyped(): boolean { return this.#typed?.solved === false; }

  /** Son çözüme dön: also the boxes say again what was typed. */
  async backToLatest() {
    if (this.#returning) return;
    this.#returning = true;
    this.#asked++;
    try {
      if (this.#opening) await this.#opening;
      await this.#goBack();
    } finally { this.#returning = false; }
  }
  async #goBack(): Promise<void> {
    if (this.error?.field === 'run') this.error = null;
    let refused: string | null = null;
    try {
      this.job = await api.backRun().catch((e: unknown) => {
        if (!(e instanceof api.ApiError) || e.field !== 'history') throw e;
        refused = e.message; // the server shows no old run any more (restarted, or another tab went on): what it has now
        return api.runStatus();
      });
    } catch (e) {
      this.error = { message: toError(e).message, field: 'run' }; // beside the button; it can be tried again
      return;
    }
    if (this.busy) this.#schedulePoll();
    // it is on screen itself now
    if (this.overlay && this.overlay.folder === this.job.folder) this.overlay = null;
    if (this.#comparing && this.#comparing.folder === this.job.folder) this.#comparing = null;
    const typed = this.#typed;
    this.#typedBack();
    if (typed && !typed.solved && typed.key !== this.templateKey) {
      if (isTensile(typed.key)) this.tensileKey = typed.key;
      this.selectTemplate(typed.key);
    }
    this.#showLatest();
    if (refused) this.error = { message: refused, field: 'run' };
  }
  #showLatest(): void {
    if (this.view !== 'result') return;
    const key = this.job?.template;
    if (key && key !== this.templateKey) {
      if (isTensile(key)) this.tensileKey = key;
      this.selectTemplate(key as TemplateKey);
      if (this.rows.length) this.show('result');
    }
    this.#leaveEmpty();
  }

  /** Karşılaştır: that run's curves go grey onto the chart (one run at a time, the last pressed); pressed again, they go. */
  async compareRun(run: api.RunInfo) {
    if (this.#comparing?.folder === run.folder) return;
    this.historyError = null;
    if (this.overlay?.folder === run.folder) {
      if (this.#comparing) this.#comparing = null; // back to the one that is still shown
      else this.removeOverlay();
      return;
    }
    this.#comparing = run;
    try {
      const got = await api.runCurves(run.folder);
      if (this.#comparing !== run) return;
      this.#comparing = null;
      if (!got.curves.length) {
        this.#historyFailed('Bu çalışmada karşılaştırılacak eğri yok.');
        return;
      }
      this.overlay = { ...got, folder: run.folder };
      if (this.view !== 'result' && this.hasOverlay) this.show('result'); // the chart is there
    } catch (e) {
      if (this.#comparing !== run) return;
      this.#comparing = null;
      this.#historyFailed(toError(e).message);
    }
  }
  /** If the curve was all there was to see, back to the screen the comparison began on. */
  removeOverlay(): void {
    this.overlay = null;
    this.#leaveEmpty(this.#cameFrom);
  }

  async stop() {
    try {
      await api.stopRun();
      if (this.job) this.job = { ...this.job, stopping: true };
    } catch (e) {
      this.error = toError(e);
    }
  }

  /** what an unanswered question about the run said; gone with the next answer */
  #unheard: string | null = null;
  async refreshJob() {
    const was = this.busy;
    try {
      this.job = await api.runStatus();
      if (this.#unheard && this.error?.message === this.#unheard) this.error = null;
      this.#unheard = null;
    } catch (e) {
      this.error = toError(e);
      if (was) { this.#unheard = this.error.message; this.#schedulePoll(); } // ANSYS may still be at work: ask again
      return;
    }
    this.#leaveEmpty(); // SimLink started again meanwhile
    if (this.busy) { this.#schedulePoll(); return; }
    if (!was) return;
    // the run just finished
    if (this.historyOpen) void this.loadRuns();
    this.#showFinished();
  }

  /** Never pulls the user away from Malzeme, the pick screen, another specimen or an open page. */
  #showFinished(): void {
    if (this.step !== 'sim' || this.view !== 'sizes' || this.job?.template !== this.templateKey) return;
    this.failedHere = !!this.page && this.job.state === 'hata';
    if (!this.job.rows.length) return;
    if (this.page) this.#finished = true;
    else this.view = 'result';
  }

  // ---------------------------------------------------------------- ters çözüm
  async startCalib() {
    if (this.fitPending) return; // the server still has the older material
    if (this.error?.field === 'calibrate') this.error = null;
    try {
      const calib = await this.#startWith('calibrate', (material_id) => api.startCalib(material_id));
      if (!calib) return;
      this.calib = calib;
      this.calibApplied = false;
      this.#scheduleCalib();
    } catch (e) {
      this.error = toError(e);
    }
  }

  async stopCalib() {
    try {
      await api.stopCalib();
      if (this.calib) this.calib = { ...this.calib, stopping: true };
    } catch (e) {
      this.error = toError(e);
    }
  }

  async applyCalib() {
    try {
      if (this.#fitRun) await this.#fitRun;
      const write = api.applyCalib(this.material?.id);
      this.#otherWrite = write;
      const m = await write;
      if (this.material) {
        this.material = { ...this.material, ...m };
        this.calibApplied = true;
      }
      if (this.error?.field === 'calibrate') this.error = null;
    } catch (e) {
      this.error = toError(e);
    }
  }

  async refreshCalib() {
    const was = this.calibBusy;
    try {
      this.calib = await api.calibStatus();
    } catch {
      if (was) this.#scheduleCalib();
      return; // the card simply stays empty
    }
    if (this.calibBusy) this.#scheduleCalib();
  }

  #scheduleCalib() {
    if (this.#calibPoll) clearTimeout(this.#calibPoll);
    this.#calibPoll = setTimeout(() => { this.#calibPoll = null; void this.refreshCalib(); }, POLL_MS);
  }

  #schedulePoll() {
    if (this.#poll) clearTimeout(this.#poll);
    this.#poll = setTimeout(() => { this.#poll = null; void this.refreshJob(); }, POLL_MS);
  }
}

export const app = new AppState();
