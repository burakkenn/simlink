import * as api from './api';
import type { CaseCount, ErrorField, JobStatus, LoadInfo, MaterialInfo, Mode, Notch, PerTemplate, Specimen, Sweep, TemplateInfo, TemplateKey, TestCurve } from './api';
import { isTensile, paramBadge, type Origin } from './view';
import { saveStep, type Step } from './theme';
import { material as malzeme } from '../material/lib/store.svelte';

export const POLL_MS = 500;
export const DEBOUNCE_MS = 250;
export const MAX_SWEPT = 2;

export interface MatInputs {
  source: 'test' | 'csv'; mode: Mode; x_col: string; y_col: string;
  E: number | null; nu: number;
}

export interface CmpInputs { files: LoadInfo[]; x_col: string; y_col: string; notch: Notch }
export const EMPTY_NOTCH: Notch = { D: null, d: null, r: null, Le: null };
/** template boxes filled by the material card; the comparison card fills the notched template */
const MATERIAL_KEYS = ['plate', 'tensile', 'flat'];
const COMPARE_KEYS = ['notched'];

export const EMPTY_SPEC: Specimen = { shape: 'round', D: null, width: null, thickness: null, L0: null, Lc: null, R: null, Dg: null };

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

  file = $state<LoadInfo | null>(null);
  mat = $state<MatInputs>({ source: 'test', mode: 'force_extension', x_col: '', y_col: '', E: 200000, nu: 0.3 });
  spec = $state<Specimen>({ ...EMPTY_SPEC });
  material = $state<MaterialInfo | null>(null);
  /** the material came from the Malzeme step ("Simülasyona geç →") and follows it; false: loaded by the material card */
  fromFit = $state(false);
  /** per template: boxes filled from the test ('test') or changed by the user ('elle') */
  origins = $state<PerTemplate<Origin>>({});
  /** per template: specimen boxes the test could not fill, with the reason */
  missing = $state<PerTemplate<string>>({});

  /** Karşılaştırma testi card (notched) */
  cmp = $state<CmpInputs>({ files: [], x_col: '', y_col: '', notch: { ...EMPTY_NOTCH } });
  cmpCurves = $state<TestCurve[]>([]);

  job = $state<JobStatus | null>(null);
  /** Çatlak başlangıcı: shared by the templates, so a limit found on one specimen is used on another */
  frac = $state<{ mode: 'off' | 'test' | 'manual'; eps: number | null }>({ mode: 'off', eps: null });
  /** Geçmiş çalışmalar card */
  historyOpen = $state(false);
  /** Which screen is open: Malzeme (MaterialFit) or Simülasyon. Both stay mounted, so a switch loses nothing. */
  step = $state<Step>('mat');
  runs = $state<api.RunInfo[]>([]);
  /** another run's curves drawn grey on the chart (Karşılaştır) */
  overlay = $state<(api.RunCurves & { folder: string }) | null>(null);
  /** ters çözüm (tensile tab) */
  calib = $state<api.CalibStatus | null>(null);
  calibApplied = $state(false);
  error = $state<ErrorField | null>(null);

  #poll: ReturnType<typeof setTimeout> | null = null;
  #calibPoll: ReturnType<typeof setTimeout> | null = null;
  #countTimer: ReturnType<typeof setTimeout> | null = null;
  #matTimer: ReturnType<typeof setTimeout> | null = null;
  #matSeq = 0; // only the newest material answer may touch the boxes
  /** the Malzeme body the server's material answers to; null: none, or a request is on its way */
  #fitSettled = $state<string | null>(null);
  #fitRun: Promise<boolean> | null = null; // one fit request at a time
  #fitEpoch = 0; // moves on when the card takes over: the answer on its way is not used
  /** the other request that writes the server's material (card, found curve): a fit is sent after it */
  #otherWrite: Promise<unknown> | null = null;
  #cmpTimer: ReturnType<typeof setTimeout> | null = null;
  #cmpSeq = 0;

  get template(): TemplateInfo | undefined { return this.templates.find((t) => t.key === this.templateKey); }
  get modelShape(): 'round' | 'flat' { return this.tensileKey === 'flat' ? 'flat' : 'round'; }
  get base(): Record<string, number> { return this.bases[this.templateKey] ?? {}; }
  get sweep(): Sweep { return this.sweeps[this.templateKey] ?? {}; }
  set sweep(s: Sweep) { this.sweeps[this.templateKey] = s; }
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
    // after a reload the "Çekme numunesi" tab opens the shape whose results the server still has
    if (this.job && isTensile(this.job.template)) this.tensileKey = this.job.template;
    await this.refreshCalib();
  }

  setStep(s: Step): void {
    if (this.step === s) return;
    this.step = s;
    void saveStep(s);
  }

  selectTemplate(key: TemplateKey) {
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
  applyFills(fills: PerTemplate<number>, missing: PerTemplate<string>, keys?: string[]) {
    for (const t of this.templates) {
      const key = t.key;
      if (keys && !keys.includes(key)) continue;
      const own = { ...(this.origins[key] ?? {}) };
      const base = { ...(this.bases[key] ?? this.#defaults(key)) };
      const defaults = this.#defaults(key);
      for (const [name, o] of Object.entries(own)) {
        if (o !== 'test' && o !== 'malzeme') continue; // a saved run's value stays until the test brings its own
        delete own[name];
        base[name] = defaults[name]; // a dropped test value must not linger under a "varsayılan" label
      }
      for (const [name, v] of Object.entries(fills[key] ?? {})) {
        if (own[name] === 'elle') continue;
        base[name] = v;
        own[name] = key === 'plate' ? 'malzeme' : 'test'; // the plate only takes E and ν, which may have been typed
      }
      this.bases[key] = base;
      this.origins[key] = own;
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
    this.#countTimer = setTimeout(async () => {
      try {
        this.count = await api.countCases(this.req());
        if (this.error?.field === 'sweep') this.error = null;
      } catch (e) {
        this.count = null;
        this.error = toError(e);
      }
    }, DEBOUNCE_MS);
  }

  // ---------------------------------------------------------------- material
  async loadFile(f: File) { await this.#loaded(() => api.loadFile(f)); }

  async #loaded(fn: () => Promise<LoadInfo>) {
    this.#leaveFit();
    try {
      const info = await fn();
      this.file = info;
      const [xi, yi] = info.guess;
      this.mat = { ...this.mat, x_col: info.columns[xi] ?? '', y_col: info.columns[yi] ?? '' };
      // a new file is a new specimen: never carry the old sizes over under a "testten" label
      this.spec = { ...EMPTY_SPEC };
      if (this.mat.source === 'test') this.setModelShape(this.spec.shape); // a Workbench CSV has no test shape
      this.error = null;
      this.material = null;
      await this.applyMaterial();
    } catch (e) {
      this.error = toError(e);
    }
  }

  setMat<K extends keyof MatInputs>(k: K, v: MatInputs[K]) {
    this.mat = { ...this.mat, [k]: v };
    if (k === 'source') { this.#leaveFit(); this.file = null; this.material = null; this.applyFills({}, {}, MATERIAL_KEYS); return; }
    this.#scheduleMaterial();
  }

  setSpec<K extends keyof Specimen>(k: K, v: Specimen[K]) {
    this.spec = { ...this.spec, [k]: v };
    if (k === 'shape') this.setModelShape(v as Specimen['shape']); // the model follows the test's shape
    this.#scheduleMaterial();
  }

  #scheduleMaterial() {
    if (this.#matTimer) clearTimeout(this.#matTimer);
    this.#matTimer = setTimeout(() => this.applyMaterial(), DEBOUNCE_MS);
  }

  async applyMaterial() {
    if (!this.file) return;
    const m = this.mat;
    this.#leaveFit(); // the card takes over
    const seq = ++this.#matSeq;
    const req: api.MaterialReq = m.source === 'test'
      ? { source: 'test', file_id: this.file.file_id, mode: m.mode, x_col: m.x_col, y_col: m.y_col, specimen: { ...this.spec }, nu: m.nu }
      : { source: 'csv', file_id: this.file.file_id, E: m.E, nu: m.nu };
    try {
      if (this.#fitRun) await this.#fitRun; // the server must get the card's material last
      if (seq !== this.#matSeq) return;
      const write = api.setMaterial(req);
      this.#otherWrite = write;
      const material = await write;
      if (seq !== this.#matSeq) return;
      this.material = material;
      this.calibApplied = false; // a rebuilt material drops the found tail
      void this.refreshCalib();
      this.applyFills(material.fills, material.missing, MATERIAL_KEYS);
      if (this.error?.field === 'material') this.error = null;
    } catch (e) {
      if (seq !== this.#matSeq) return;
      this.material = null;
      this.applyFills({}, {}, MATERIAL_KEYS);
      this.error = toError(e);
    }
  }

  // ---------------------------------------------------------------- material from the Malzeme step
  /** What the Malzeme step shows, as the body of /api/material/fit; null: nothing usable there. */
  fitBody(): api.FitReq | null {
    if (!malzeme.result || malzeme.stale) return null;
    const average = malzeme.averageBody();
    if (average) return { average, specimen: null };
    const single = malzeme.requestBody();
    return single ? { single, specimen: null } : null;
  }

  /**
   * The server's material is not (yet) what Malzeme shows. Çöz waits and the summary is dimmed, so the numbers
   * on screen, the material on the server and what Çöz solves are always the same material.
   */
  get fitPending(): boolean {
    if (!this.fromFit || !malzeme.file || malzeme.stale) return false;
    if (malzeme.pending) return true;
    const body = this.fitBody();
    return !!body && JSON.stringify(body) !== this.#fitSettled;
  }

  /** Changes whenever followMalzeme has something to look at. */
  get fitSignal(): string {
    return JSON.stringify([!!malzeme.file, malzeme.pending, this.fitBody()]);
  }

  /** "Simülasyona geç →": the simulation material becomes what Malzeme shows. Returns false (and says why on Malzeme) if the server refuses. */
  async useFitMaterial(): Promise<boolean> {
    if (!this.fitBody()) return false;
    this.fromFit = true;
    this.#fitSettled = null; // the button always sends
    return this.#pump();
  }

  /** After a reload: the work Malzeme reopened is handed over again, unless the card has loaded a material. */
  async restoreFit(): Promise<void> {
    if (this.fromFit || this.file || this.material) return;
    await this.useFitMaterial();
  }

  /** While the material came from Malzeme, the simulation follows it, once Malzeme has its own answer. */
  followMalzeme(): void {
    if (!this.fromFit || malzeme.pending) return; // Malzeme debounces and recalculates first
    if (this.fitBody()) { void this.#pump(); return; }
    // no result there (emptied or failed): the summary is empty again and Çöz waits for a material
    this.#fitSettled = null;
    this.material = null;
    this.applyFills({}, {}, MATERIAL_KEYS);
    if (!malzeme.file) this.#leaveFit(); // "Boş hâle dön": the next test needs a new hand-off
  }

  #pump(): Promise<boolean> {
    this.#fitRun ??= this.#sendLatest().finally(() => { this.#fitRun = null; });
    return this.#fitRun;
  }

  /** Sends until the server holds what Malzeme shows now; an outdated answer is dropped. */
  async #sendLatest(): Promise<boolean> {
    for (;;) {
      if (this.#otherWrite) await this.#otherWrite.catch(() => {});
      const epoch = this.#fitEpoch;
      const body = this.fromFit ? this.fitBody() : null;
      if (!body) return false;
      const key = JSON.stringify(body);
      if (key === this.#fitSettled) return !!this.material;
      this.#fitSettled = null;
      ++this.#matSeq; // an older answer of the material card must not overwrite this one
      let info: api.FitInfo | null = null;
      let failed = '';
      try {
        info = await api.fitMaterial(body);
      } catch (e) {
        failed = toError(e).message;
      }
      const now = this.fitBody();
      if (epoch !== this.#fitEpoch || !now || JSON.stringify(now) !== key) continue;
      this.#fitSettled = key;
      this.material = info;
      if (!info) {
        this.applyFills({}, {}, MATERIAL_KEYS);
        malzeme.error = { message: failed, field: 'genel' }; // shown in Malzeme's own error line: that is where the cause is fixed
        return false;
      }
      this.calibApplied = false; // a rebuilt material drops the found tail
      void this.refreshCalib();
      this.applyFills(info.fills, info.missing, MATERIAL_KEYS);
      if (malzeme.error?.field === 'genel') malzeme.error = null;
      return true;
    }
  }

  #leaveFit() {
    this.fromFit = false;
    this.#fitSettled = null;
    ++this.#fitEpoch;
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
    this.cmp = { ...this.cmp, files: this.cmp.files.filter((_, j) => j !== i) };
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
    try {
      this.job = await api.startRun(this.req());
      this.#schedulePoll();
    } catch (e) {
      this.error = toError(e);
    }
  }

  /** "Ağı bir adım daha sıklaştır": one finer mesh for the last run's unsettled cases. */
  async refineMesh() {
    this.error = null;
    try {
      this.job = await api.refineRun();
      this.#schedulePoll();
    } catch (e) {
      this.error = toError(e);
    }
  }

  // ---------------------------------------------------------------- Geçmiş
  async toggleHistory() {
    this.historyOpen = !this.historyOpen;
    if (this.historyOpen) await this.loadRuns();
  }

  async loadRuns() {
    try {
      this.runs = await api.listRuns();
    } catch (e) {
      this.error = toError(e);
    }
  }

  /** Aç: the old run's results come on screen; its sizes fill the boxes. The material stays. */
  async openRun(run: api.RunInfo) {
    this.error = null;
    try {
      this.job = await api.openRun(run.folder);
    } catch (e) {
      this.error = toError(e);
      return;
    }
    const key = run.template;
    if (isTensile(key)) this.tensileKey = key;
    this.selectTemplate(key);
    const first = this.job.rows[0]?.params;
    if (first) {
      this.bases[key] = { ...this.base, ...first };
      this.origins[key] = Object.fromEntries(Object.keys(first).map((k) => [k, 'run' as Origin]));
    }
    this.sweeps[key] = {};
    if (this.overlay && this.overlay.template !== key) this.overlay = null;
    this.scheduleCount();
  }

  /** Son çözüme dön */
  async backToLatest() {
    try {
      this.job = await api.backRun();
    } catch (e) {
      this.error = toError(e);
    }
  }

  /** Karşılaştır: that run's curves go grey onto the chart (one run at a time). */
  async compareRun(run: api.RunInfo) {
    try {
      this.overlay = { ...(await api.runCurves(run.folder)), folder: run.folder };
    } catch (e) {
      this.error = toError(e);
    }
  }

  async stop() {
    try {
      await api.stopRun();
      if (this.job) this.job = { ...this.job, stopping: true };
    } catch (e) {
      this.error = toError(e);
    }
  }

  async refreshJob() {
    const was = this.busy;
    try {
      this.job = await api.runStatus();
    } catch (e) {
      this.error = toError(e);
      return;
    }
    if (this.busy) this.#schedulePoll();
    else if (was && this.historyOpen) void this.loadRuns(); // the run just finished: it joins the list
  }

  // ---------------------------------------------------------------- ters çözüm
  async startCalib() {
    if (this.error?.field === 'calibrate') this.error = null;
    try {
      this.calib = await api.startCalib();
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
      const write = api.applyCalib();
      this.#otherWrite = write;
      const m = await write;
      if (this.material) this.material = { ...this.material, ...m };
      this.calibApplied = true;
      if (this.error?.field === 'calibrate') this.error = null;
    } catch (e) {
      this.error = toError(e);
    }
  }

  async refreshCalib() {
    try {
      this.calib = await api.calibStatus();
    } catch {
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
