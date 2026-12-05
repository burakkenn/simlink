import * as api from './api';
import type { CaseCount, ErrorField, JobStatus, LoadInfo, MaterialInfo, Mode, Sweep, TemplateInfo } from './api';

export const POLL_MS = 500;
export const DEBOUNCE_MS = 250;
export const MAX_SWEPT = 2;

export interface MatInputs {
  source: 'test' | 'csv'; mode: Mode; x_col: string; y_col: string;
  A0: number | null; L0: number | null; E: number | null; nu: number;
}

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
  mat = $state<MatInputs>({ source: 'test', mode: 'force_extension', x_col: '', y_col: '', A0: null, L0: null, E: 200000, nu: 0.3 });
  material = $state<MaterialInfo | null>(null);

  job = $state<JobStatus | null>(null);
  error = $state<ErrorField | null>(null);

  #poll: ReturnType<typeof setTimeout> | null = null;
  #countTimer: ReturnType<typeof setTimeout> | null = null;
  #matTimer: ReturnType<typeof setTimeout> | null = null;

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
    this.scheduleCount();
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

  req(): api.StudyReq {
    return { template: this.templateKey, base: { ...this.base }, sweep: this.templateKey === 'plate' ? { ...this.sweep } : {} };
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
        A0: info.defaults.A0 ?? this.mat.A0, L0: info.defaults.L0 ?? this.mat.L0,
        mode: info.is_sample ? 'force_extension' : this.mat.mode };
      this.error = null;
      this.material = null;
      await this.applyMaterial();
    } catch (e) {
      this.error = toError(e);
    }
  }

  setMat<K extends keyof MatInputs>(k: K, v: MatInputs[K]) {
    this.mat = { ...this.mat, [k]: v };
    if (k === 'source') { this.file = null; this.material = null; return; }
    if (this.#matTimer) clearTimeout(this.#matTimer);
    this.#matTimer = setTimeout(() => this.applyMaterial(), DEBOUNCE_MS);
  }

  async applyMaterial() {
    if (!this.file) return;
    const m = this.mat;
    try {
      this.material = await api.setMaterial(m.source === 'test'
        ? { source: 'test', file_id: this.file.file_id, mode: m.mode, x_col: m.x_col, y_col: m.y_col, A0: m.A0, L0: m.L0, nu: m.nu }
        : { source: 'csv', file_id: this.file.file_id, E: m.E, nu: m.nu });
      if (this.error?.field === 'material') this.error = null;
    } catch (e) {
      this.material = null;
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
