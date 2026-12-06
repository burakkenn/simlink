import * as api from './api';
import type { CaseCount, ErrorField, JobStatus, LoadInfo, MaterialInfo, Mode, PerTemplate, Specimen, Sweep, TemplateInfo } from './api';
import { paramBadge, type Origin } from './view';

export const POLL_MS = 500;
export const DEBOUNCE_MS = 250;
export const MAX_SWEPT = 2;

export interface MatInputs {
  source: 'test' | 'csv'; mode: Mode; x_col: string; y_col: string;
  E: number | null; nu: number;
}

export const EMPTY_SPEC: Specimen = { shape: 'round', D: null, width: null, thickness: null, L0: null, Lc: null, R: null, Dg: null };

function toError(e: unknown): ErrorField {
  if (e instanceof api.ApiError) return { message: e.message, field: e.field };
  return { message: e instanceof Error ? e.message : 'Beklenmeyen hata.', field: 'genel' };
}

export class AppState {
  templates = $state<TemplateInfo[]>([]);
  templateKey = $state<'plate' | 'tensile'>('plate');
  /** per template, so switching back keeps what was typed */
  bases = $state<Record<string, Record<string, number>>>({});
  /** per template too; only the plate template sweeps today */
  sweeps = $state<Record<string, Sweep>>({});
  count = $state<CaseCount | null>(null);

  file = $state<LoadInfo | null>(null);
  mat = $state<MatInputs>({ source: 'test', mode: 'force_extension', x_col: '', y_col: '', E: 200000, nu: 0.3 });
  spec = $state<Specimen>({ ...EMPTY_SPEC });
  material = $state<MaterialInfo | null>(null);
  /** per template: boxes filled from the test ('test') or changed by the user ('elle') */
  origins = $state<PerTemplate<Origin>>({});
  /** per template: specimen boxes the test could not fill, with the reason */
  missing = $state<PerTemplate<string>>({});

  job = $state<JobStatus | null>(null);
  error = $state<ErrorField | null>(null);

  #poll: ReturnType<typeof setTimeout> | null = null;
  #countTimer: ReturnType<typeof setTimeout> | null = null;
  #matTimer: ReturnType<typeof setTimeout> | null = null;
  #matSeq = 0; // only the newest material answer may touch the boxes

  get template(): TemplateInfo | undefined { return this.templates.find((t) => t.key === this.templateKey); }
  get base(): Record<string, number> { return this.bases[this.templateKey] ?? {}; }
  get sweep(): Sweep { return this.sweeps[this.templateKey] ?? {}; }
  set sweep(s: Sweep) { this.sweeps[this.templateKey] = s; }
  get busy(): boolean { return !!this.job && api.BUSY_STATES.includes(this.job.state); }

  async init() {
    try {
      this.templates = await api.templates();
      this.selectTemplate(this.templateKey);
    } catch (e) {
      this.error = toError(e);
    }
    await this.refreshJob();
  }

  selectTemplate(key: 'plate' | 'tensile') {
    this.templateKey = key;
    const t = this.template;
    if (t && !this.bases[key]) this.bases[key] = Object.fromEntries(t.params.map((p) => [p.name, p.default]));
    this.error = null;
    this.scheduleCount();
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

  /** Put the material's values into every template's boxes, except those the user changed. */
  applyFills(fills: PerTemplate<number>, missing: PerTemplate<string>) {
    for (const t of this.templates) {
      const key = t.key;
      const own = { ...(this.origins[key] ?? {}) };
      const base = { ...(this.bases[key] ?? this.#defaults(key)) };
      const defaults = this.#defaults(key);
      for (const [name, o] of Object.entries(own)) {
        if (o !== 'test') continue;
        delete own[name];
        base[name] = defaults[name]; // a dropped test value must not linger under a "varsayılan" label
      }
      for (const [name, v] of Object.entries(fills[key] ?? {})) {
        if (own[name] === 'elle') continue;
        base[name] = v;
        own[name] = 'test';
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
    return this.templateKey === 'plate' ? this.sweep : {};
  }

  req(): api.StudyReq {
    return { template: this.templateKey, base: { ...this.base }, sweep: this.templateKey === 'plate' ? { ...this.sweep } : {},
      sources: this.sources() };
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
  async loadSample() { await this.#loaded(() => api.loadSample()); }

  async #loaded(fn: () => Promise<LoadInfo>) {
    try {
      const info = await fn();
      this.file = info;
      const [xi, yi] = info.guess;
      this.mat = { ...this.mat, x_col: info.columns[xi] ?? '', y_col: info.columns[yi] ?? '',
        mode: info.is_sample ? 'force_extension' : this.mat.mode };
      // a new file is a new specimen: never carry the sample's sizes over under a "testten" label
      this.spec = { ...EMPTY_SPEC, ...(info.defaults.specimen ?? {}) };
      this.error = null;
      this.material = null;
      await this.applyMaterial();
    } catch (e) {
      this.error = toError(e);
    }
  }

  setMat<K extends keyof MatInputs>(k: K, v: MatInputs[K]) {
    this.mat = { ...this.mat, [k]: v };
    if (k === 'source') { this.file = null; this.material = null; this.applyFills({}, {}); return; }
    this.#scheduleMaterial();
  }

  setSpec<K extends keyof Specimen>(k: K, v: Specimen[K]) {
    this.spec = { ...this.spec, [k]: v };
    this.#scheduleMaterial();
  }

  #scheduleMaterial() {
    if (this.#matTimer) clearTimeout(this.#matTimer);
    this.#matTimer = setTimeout(() => this.applyMaterial(), DEBOUNCE_MS);
  }

  async applyMaterial() {
    if (!this.file) return;
    const m = this.mat;
    const seq = ++this.#matSeq;
    try {
      const material = await api.setMaterial(m.source === 'test'
        ? { source: 'test', file_id: this.file.file_id, mode: m.mode, x_col: m.x_col, y_col: m.y_col, specimen: { ...this.spec }, nu: m.nu }
        : { source: 'csv', file_id: this.file.file_id, E: m.E, nu: m.nu });
      if (seq !== this.#matSeq) return;
      this.material = material;
      this.applyFills(material.fills, material.missing);
      if (this.error?.field === 'material') this.error = null;
    } catch (e) {
      if (seq !== this.#matSeq) return;
      this.material = null;
      this.applyFills({}, {});
      this.error = toError(e);
    }
  }

  // ---------------------------------------------------------------- run
  async runStudy() {
    this.error = null;
    try {
      this.job = await api.startRun(this.req());
      this.#schedulePoll();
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
    try {
      this.job = await api.runStatus();
    } catch (e) {
      this.error = toError(e);
      return;
    }
    if (this.busy) this.#schedulePoll();
  }

  #schedulePoll() {
    if (this.#poll) clearTimeout(this.#poll);
    this.#poll = setTimeout(() => { this.#poll = null; void this.refreshJob(); }, POLL_MS);
  }
}

export const app = new AppState();
