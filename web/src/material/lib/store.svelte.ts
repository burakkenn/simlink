import * as api from './api';
import type { AnalyzeReq, AnalyzeResult, AverageReq, ErrorField, LoadInfo, Member, Mode, Req, TableInfo } from './api';
import * as works from './works';
import type { KV, Sizes, Work } from './works';
import { area, sameArea } from './area';
import type { Specimen as TestSpecimen } from '../../lib/api';

export const DEBOUNCE_MS = 250;
export const MAX_FILES = 30;

export interface Inputs extends Sizes {
  mode: Mode;
  x_col: string;
  y_col: string;
  A0: number | null;
  L0: number | null;
  nu: number;
  z_pct: number | null;
  alpha: number | null;
  range: [number, number] | null;
  /** Continues the curve when the extensometer (x_col) stops mid-test; null: none. */
  x2_col: string | null;
  /** E typed in by the user, in GPa (shared by all specimens); null: measured from the data. */
  E_fixed: number | null;
}

/** Inputs that belong to one specimen; nu, z_pct, alpha and E_fixed are shared by all of them. */
type OwnInputs = Pick<Inputs, 'mode' | 'x_col' | 'y_col' | 'A0' | 'L0' | 'range' | 'x2_col' | keyof Sizes>;

export interface Specimen {
  info: LoadInfo;
  own: OwnInputs;
  included: boolean;
}

/** `view` value for the average of all included specimens. */
export const AVERAGE = -1;

type InputKey = keyof Inputs;
/** Changing these makes the old E range meaningless, so it returns to auto. */
const RANGE_RESET: InputKey[] = ['mode', 'x_col', 'y_col', 'A0', 'L0', 'x2_col', 'E_fixed'];
/** A₀ and L₀ only make the stress and strain of a force–extension test; otherwise they are just model sizes. */
const movesRange = (k: InputKey, mode: Mode) =>
  RANGE_RESET.includes(k) && (mode === 'force_extension' || (k !== 'A0' && k !== 'L0'));

const emptySizes = (): Sizes => ({ shape: 'round', D: null, width: null, thickness: null, Lc: null, R: null, Dg: null });
/** Changing these moves A₀ (which a typed value then loses). */
const AREA_SIZES: InputKey[] = ['shape', 'D', 'width', 'thickness'];

/**
 * A₀ after a size or the shape changed: the area of the sizes; while they are incomplete only the file's
 * own A₀ stays (a typed one and one from older sizes no longer describe this specimen).
 */
function areaOf(o: Sizes & { A0: number | null }, fileA0: number | null): number | null {
  const a = o.shape === 'round' ? area('round', o.D) : area('flat', o.width, o.thickness);
  // exact; only the box rounds it. The header's own value stays the file's when the sizes give the same area
  if (a !== null) return sameArea(a, fileA0) ? fileA0 : a;
  return o.A0 === fileA0 ? o.A0 : null;
}

const sameOwn = (k: keyof OwnInputs, a: OwnInputs, b: OwnInputs) => (k === 'A0' ? sameArea(a.A0, b.A0) : a[k] === b[k]);

const ownOf = (i: Inputs): OwnInputs => ({
  mode: i.mode, x_col: i.x_col, y_col: i.y_col, A0: i.A0, L0: i.L0, range: i.range ? [...i.range] : null, x2_col: i.x2_col,
  shape: i.shape, D: i.D, width: i.width, thickness: i.thickness, Lc: i.Lc, R: i.R, Dg: i.Dg,
});

const defaultInputs = (): Inputs => ({
  ...emptySizes(), mode: 'stress_strain', x_col: '', y_col: '', A0: null, L0: null,
  nu: 0.3, z_pct: null, alpha: null, range: null, x2_col: null, E_fixed: null,
});

const mpaOf = (gpa: number | null) => (gpa === null ? null : gpa * 1000);

function ownInputs(info: LoadInfo): OwnInputs {
  const [xi, yi] = info.guess;
  return {
    ...emptySizes(),
    mode: info.mode_guess,
    x_col: info.columns[xi] ?? '',
    y_col: info.columns[yi] ?? '',
    A0: info.defaults.A0,
    L0: info.defaults.L0,
    range: null,
    x2_col: info.guess_x2 === null || info.guess_x2 === undefined ? null : info.columns[info.guess_x2] ?? null,
  };
}

/** One loaded file as its specimens: itself first, then any others written into the same file. */
const specimensOf = (info: LoadInfo): LoadInfo[] => [info, ...(info.more ?? [])];

function toError(e: unknown): ErrorField {
  if (e instanceof api.ApiError) return { message: e.message, field: e.field };
  console.error(e); // a bug, not a message for the user
  return { message: 'Beklenmeyen hata.', field: 'genel' };
}

export class AppState {
  file = $state<LoadInfo | null>(null);
  inputs = $state<Inputs>(defaultInputs());
  result = $state<AnalyzeResult | null>(null);
  error = $state<ErrorField | null>(null);
  busy = $state(false);
  /** An input changed and the recalculation has not finished yet: results are shown dimmed. */
  pending = $state(false);
  /** Filled only when several files were loaded together; `file` and `inputs` then follow `view`. */
  specimens = $state<Specimen[]>([]);
  members = $state<Member[]>([]);
  view = $state(AVERAGE);
  /** Files left out of the last load because they could not be read. */
  skipped = $state<string | null>(null);
  /** The user's name for this work; empty: none. */
  title = $state('');
  /** A loaded Workbench table (instead of a test file): no curve analysis, E is typed in. */
  table = $state<TableInfo | null>(null);
  /** E of the table, GPa. */
  tableE = $state<number | null>(null);
  /** The open work was reopened by the page load. */
  restored = false;
  /** Recent works for the empty screen, newest first. */
  recent = $state<Work[]>([]);
  /** Shown once when the last work could not be reopened. */
  notice = $state<string | null>(null);
  seq = 0;
  private failed = $state(false);
  private workId: string | null = null;
  private kv: KV | null;
  private timer: ReturnType<typeof setTimeout> | null = null;

  constructor(kv: KV | null = typeof window === 'undefined' ? null : window.localStorage) {
    this.kv = kv;
    this.recent = works.listWorks(kv);
  }

  /** Something is open: a test or a table. */
  get hasWork(): boolean { return this.file !== null || this.table !== null; }
  get multi(): boolean { return this.specimens.length > 1; }
  /** The last calculation failed, so the results on screen belong to earlier inputs. */
  get stale(): boolean { return this.failed && this.result !== null; }
  /** Average screen: the specimens do not share this input. */
  mixed(k: keyof OwnInputs): boolean {
    return this.isAverage && this.specimens.some((s) => !sameOwn(k, s.own, this.specimens[0].own));
  }
  get isAverage(): boolean { return this.multi && this.view === AVERAGE; }

  /** What the analysis of one specimen (and the hand-off to Simülasyona) sends; null: no file open. */
  requestBody(): AnalyzeReq | null {
    if (!this.file) return null;
    const i = this.inputs;
    return {
      file_id: this.file.file_id,
      mode: i.mode, x_col: i.x_col, y_col: i.y_col,
      A0: i.mode === 'force_extension' ? i.A0 : null,
      L0: i.mode === 'force_extension' ? i.L0 : null,
      nu: i.nu, z_pct: i.z_pct, alpha: i.alpha, range: i.range ? [...i.range] : null, x2_col: i.x2_col,
      E_fixed: mpaOf(i.E_fixed),
    };
  }

  /** The same for the average of the loaded specimens; null: not an average screen. */
  averageBody(): AverageReq | null {
    if (!this.file || !this.isAverage) return null;
    const i = this.inputs;
    return {
      specimens: this.specimens.map(({ info, own, included }) => ({
        file_id: info.file_id, mode: own.mode, x_col: own.x_col, y_col: own.y_col,
        A0: own.mode === 'force_extension' ? own.A0 : null,
        L0: own.mode === 'force_extension' ? own.L0 : null,
        range: own.range ? [...own.range] : null, included, x2_col: own.x2_col,
      })),
      nu: i.nu, z_pct: i.z_pct, alpha: i.alpha, E_fixed: mpaOf(i.E_fixed),
    };
  }

  /**
   * The test's specimen for the model sizes. Average: the mean of each size over the included specimens; a size
   * any of them lacks is left out, and specimens of different shapes send nothing.
   */
  specimenBody(): TestSpecimen | null {
    if (!this.hasWork) return null;
    const list: OwnInputs[] = this.isAverage
      ? this.specimens.filter((s, k) => s.included && !this.members[k]?.error).map((s) => s.own)
      : [this.inputs];
    if (!list.length || list.some((o) => o.shape !== list[0].shape)) return null;
    // a table has no test behind it: with nothing entered (the shape as it starts) there is no specimen
    const sizes = ['D', 'width', 'thickness', 'L0', 'Lc', 'R', 'Dg'] as const;
    if (this.table && list[0].shape === 'round' && sizes.every((k) => list[0][k] === null)) return null;
    const mean = (k: 'D' | 'width' | 'thickness' | 'L0' | 'Lc' | 'R' | 'Dg'): number | null => {
      if (list.some((o) => o[k] === null)) return null;
      return Number((list.reduce((sum, o) => sum + (o[k] as number), 0) / list.length).toPrecision(12));
    };
    const round = list[0].shape === 'round';
    return {
      shape: list[0].shape, D: round ? mean('D') : null, width: round ? null : mean('width'),
      thickness: round ? null : mean('thickness'), L0: mean('L0'), Lc: mean('Lc'), R: mean('R'), Dg: mean('Dg'),
    };
  }

  request(): Req | null {
    return this.averageBody() ?? this.requestBody();
  }

  setInput<K extends InputKey>(key: K, value: Inputs[K]) {
    // a grip diameter is not a grip width: another shape starts without it
    const reshaped = key === 'shape' && this.inputs.shape !== value;
    this.inputs[key] = value;
    if (movesRange(key, this.inputs.mode)) this.inputs.range = null;
    this.storeOwn(key, value);
    if (key === 'shape' && this.isAverage) {
      const Dg = this.specimens[0].own.Dg;
      this.inputs.Dg = this.specimens.every((s) => s.own.Dg === Dg) ? Dg : null;
    } else if (reshaped) {
      this.inputs.Dg = null;
      this.storeOwn('Dg', null);
    }
    if (AREA_SIZES.includes(key)) this.fillArea();
    this.changed();
  }

  setTableE(v: number | null) {
    this.tableE = v;
    this.changed();
  }

  /** A₀ follows the sizes; on the average screen every specimen has its own (storeOwn has set them). */
  private fillArea() {
    const i = this.inputs;
    let A0: number | null;
    if (this.isAverage) {
      A0 = this.specimens.every((s) => sameOwn('A0', s.own, this.specimens[0].own)) ? this.specimens[0].own.A0 : null;
    } else {
      A0 = areaOf(i, this.file?.defaults.A0 ?? null);
      if (this.multi) this.specimens[this.view].own.A0 = A0;
    }
    if (!sameArea(A0, i.A0) && i.mode === 'force_extension') {
      i.range = null;
      if (this.multi && !this.isAverage) this.specimens[this.view].own.range = null;
    }
    i.A0 = A0;
  }

  private changed() {
    if (!this.hasWork) return;
    this.pending = true;
    this.clearTimer();
    this.timer = setTimeout(() => {
      this.timer = null;
      void this.runAnalyze();
    }, DEBOUNCE_MS);
  }

  /** Keeps a specimen's own inputs; changed on the average screen, they apply to every specimen. */
  private storeOwn(key: InputKey, value: unknown) {
    if (!this.multi) return;
    // one E for all of them: every specimen's own range starts again, as the one on the screen does
    if (key === 'E_fixed') for (const s of this.specimens) s.own.range = null;
    for (const s of this.isAverage ? this.specimens : [this.specimens[this.view]]) {
      if (!(key in s.own)) return;
      if ((key === 'x_col' || key === 'y_col' || (key === 'x2_col' && value !== null))
        && !s.info.columns.includes(value as string)) continue;
      if (key === 'shape' && s.own.shape !== value) s.own.Dg = null;
      (s.own as Record<string, unknown>)[key] = value;
      if (movesRange(key, s.own.mode)) s.own.range = null;
      if (this.isAverage && AREA_SIZES.includes(key)) {
        const A0 = areaOf(s.own, s.info.defaults.A0);
        if (!sameArea(A0, s.own.A0) && s.own.mode === 'force_extension') s.own.range = null;
        s.own.A0 = A0;
      }
    }
  }

  /** Puts the shown specimen (or the values common to all) into `file` and `inputs`. */
  private syncInputs() {
    const s = this.specimens[Math.max(this.view, 0)];
    const own: OwnInputs = { ...s.own, range: s.own.range ? [...s.own.range] : null };
    if (this.isAverage) {
      own.range = null;
      for (const k of ['A0', 'L0', 'x2_col', 'D', 'width', 'thickness', 'Lc', 'R', 'Dg'] as const) {
        if (this.specimens.some((o) => !sameOwn(k, o.own, s.own))) own[k] = null;
      }
    }
    this.file = s.info;
    this.inputs = { ...this.inputs, ...own };
  }

  /** Shows one specimen, or the average with AVERAGE. */
  async show(view: number): Promise<void> {
    if (!this.multi || view === this.view) return;
    this.view = view;
    this.result = null; // never show one specimen's numbers under another one's name
    this.error = null;
    this.syncInputs();
    await this.runAnalyze();
  }

  async toggle(i: number): Promise<void> {
    const s = this.specimens[i];
    if (s.included && this.specimens.filter((o) => o.included).length === 1) return;
    s.included = !s.included;
    if (this.isAverage) await this.runAnalyze();
    else this.remember();
  }

  async runAnalyze(): Promise<void> {
    this.clearTimer();
    if (this.table) { // nothing to calculate
      this.pending = false;
      this.remember();
      return;
    }
    const req = this.request();
    if (!req) return;
    const mine = ++this.seq;
    this.busy = true;
    this.pending = true;
    try {
      const r = await api.analyze(req);
      if (mine !== this.seq) return;
      this.result = r;
      this.failed = false;
      if (r.members) this.members = r.members;
      else if (this.multi && this.members[this.view]) {
        this.members[this.view] = { E: r.results.E, uts: r.results.uts, error: null,
          warn: r.notes.some((n) => n.kind === 'uyarı' && n.area === 'genel') };
      }
      this.error = null;
      this.remember();
    } catch (e) {
      if (mine !== this.seq) return;
      this.error = toError(e); // previous result stays
      this.failed = true;
    }
    if (mine === this.seq) {
      this.busy = false;
      this.pending = this.timer !== null;
    }
  }

  async loadFile(f: File): Promise<void> {
    await this.adopt(async () => specimensOf(await api.load(f)));
  }

  /** Several files together are repeated tests of one material: the average is shown first. */
  async loadFiles(files: File[]): Promise<void> {
    if (files.length === 0) return;
    if (files.length === 1) return this.loadFile(files[0]);
    if (files.length > MAX_FILES) {
      this.error = { message: `En fazla ${MAX_FILES} dosya birlikte yüklenebilir.`, field: 'file' };
      return;
    }
    const sorted = [...files].sort((a, b) => a.name.localeCompare(b.name, 'tr', { numeric: true }));
    let bad: string[] = [];
    const ok = await this.adopt(async () => {
      const done = await Promise.allSettled(sorted.map((f) => api.load(f)));
      const infos = done.flatMap((d) => (d.status === 'fulfilled' ? specimensOf(d.value) : []));
      if (!infos.length) throw (done[0] as PromiseRejectedResult).reason;
      bad = sorted.filter((_, i) => done[i].status === 'rejected').map((f) => f.name);
      return infos;
    });
    if (ok && bad.length) this.skipped = `Okunamadı: ${bad.join(', ')}`;
  }

  /** A ready Workbench table: a work like any other. */
  async loadTable(f: File): Promise<void> {
    const mine = ++this.loadSeq;
    this.busy = true;
    let table: TableInfo;
    try {
      table = await api.loadTable(f);
    } catch (e) {
      if (mine !== this.loadSeq) return;
      this.error = toError(e);
      this.busy = false;
      return;
    }
    if (mine !== this.loadSeq) return;
    this.clear();
    this.workId = works.newId();
    this.table = table;
    this.remember();
  }

  async loadSample(): Promise<void> {
    await this.adopt(async () => [await api.sample()]);
  }

  /**
   * Adds files to what is open: one open file becomes the first specimen of a group.
   * New specimens copy the mode, columns and shape that every current specimen shares. Sizes belong to one specimen,
   * except in a force–extension test, which needs A₀ and L₀: what the new file's header does not say comes from
   * the current specimens if they share it, A₀ always together with the shape and D / W / t it belongs to.
   */
  async addFiles(files: File[]): Promise<void> {
    if (!this.file || !files.length) return;
    const i = this.inputs;
    const base: Specimen[] = this.multi ? this.specimens : [{ info: this.file, included: true, own: ownOf(i) }];
    if (base.length + files.length > MAX_FILES) {
      this.error = { message: `En fazla ${Math.max(0, MAX_FILES - base.length)} dosya daha ekleyebilirsin (şu an ${base.length} numune var).`, field: 'file' };
      return;
    }
    const mine = ++this.loadSeq;
    const sorted = [...files].sort((a, b) => a.name.localeCompare(b.name, 'tr', { numeric: true }));
    const done = await Promise.allSettled(sorted.map((f) => api.load(f)));
    if (mine !== this.loadSeq) return;
    const infos = done.flatMap((d) => (d.status === 'fulfilled' ? specimensOf(d.value) : []));
    if (!infos.length) {
      this.error = toError((done[0] as PromiseRejectedResult).reason);
      return;
    }
    const shared: Partial<OwnInputs> = {};
    const same = (k: keyof OwnInputs) => base.every((s) => sameOwn(k, s.own, base[0].own));
    for (const k of ['mode', 'x_col', 'y_col', 'x2_col', 'shape'] as const) {
      if (same(k)) (shared as Record<string, unknown>)[k] = base[0].own[k];
    }
    const { shape, D, width, thickness, A0, L0 } = base[0].own;
    const group = (['shape', 'D', 'width', 'thickness', 'A0'] as const).every(same) ? { shape, D, width, thickness, A0 } : null;
    const added = infos.map((info) => {
      const own = { ...ownInputs(info), ...shared };
      if (own.mode === 'force_extension') {
        if (group && info.defaults.A0 === null) Object.assign(own, group);
        if (info.defaults.L0 === null && same('L0')) own.L0 = L0;
      }
      if (!info.columns.includes(own.x_col) || !info.columns.includes(own.y_col)) {
        Object.assign(own, { x_col: ownInputs(info).x_col, y_col: ownInputs(info).y_col });
      }
      if (own.x2_col !== null && !info.columns.includes(own.x2_col)) own.x2_col = ownInputs(info).x2_col;
      return { info, own, included: true };
    });
    const bad = sorted.filter((_, k) => done[k].status === 'rejected').map((f) => f.name);
    this.clearTimer();
    this.seq++;
    this.specimens = [...base, ...added];
    this.members = [];
    this.view = AVERAGE;
    this.result = null;
    this.error = null;
    this.skipped = bad.length ? `Okunamadı: ${bad.join(', ')}` : null;
    this.syncInputs();
    await this.runAnalyze();
  }

  private loadSeq = 0;

  private async adopt(fetchInfo: () => Promise<LoadInfo[]>): Promise<boolean> {
    const mineLoad = ++this.loadSeq;
    const empty = !this.file;
    if (empty) this.busy = true;
    let infos: LoadInfo[];
    try {
      infos = await fetchInfo();
    } catch (e) {
      if (mineLoad !== this.loadSeq) return false;
      // A failed load changes nothing: previous file, inputs, result and timers stay as they were.
      this.error = toError(e);
      if (empty) this.busy = false;
      return false;
    }
    if (mineLoad !== this.loadSeq) return false;
    this.clearTimer();
    this.seq++; // drops any in-flight analyze of the previous file
    this.result = null;
    this.error = null;
    this.skipped = null;
    this.members = [];
    this.view = AVERAGE;
    this.notice = null;
    this.table = null;
    this.tableE = null;
    this.failed = false;
    this.restored = false;
    this.workId = works.newId();
    this.title = '';
    this.specimens = infos.length > 1 ? infos.map((info) => ({ info, own: ownInputs(info), included: true })) : [];
    this.file = infos[0];
    this.inputs = { ...defaultInputs(), ...ownInputs(infos[0]) };
    if (this.multi) this.syncInputs();
    await this.runAnalyze();
    return mineLoad === this.loadSeq;
  }

  setTitle(t: string) {
    this.title = t;
    if (this.result || this.table) this.remember();
  }

  /** Writes the open work to the recent list (after every successful calculation). */
  private remember() {
    if (!this.hasWork || !this.workId) return;
    const i = this.inputs;
    const specimens = this.multi
      ? this.specimens.map(({ info, own, included }) => ({ info, own: { ...own }, included }))
      : [{ info: this.file ?? { file_id: this.table!.file_id, name: this.table!.name } as LoadInfo,
          included: true, own: ownOf(i) }];
    works.saveWork(this.kv, $state.snapshot({
      id: this.workId, title: this.title.trim(), savedAt: Date.now(), specimens,
      shared: { nu: i.nu, z_pct: i.z_pct, alpha: i.alpha, E_fixed: i.E_fixed }, view: this.view,
      ...(this.table ? { table: { E: this.tableE } } : {}),
    }) as Work);
    this.recent = works.listWorks(this.kv);
  }

  /** Reopens a saved work; opened by hand, a work whose file the server no longer has is removed from the list. */
  async open(id: string, silent = false): Promise<void> {
    const w = this.recent.find((r) => r.id === id) ?? works.listWorks(this.kv).find((r) => r.id === id);
    if (!w) return;
    this.clearTimer();
    this.seq++;
    const mine = ++this.loadSeq;
    this.notice = null;
    this.result = null;
    this.error = null;
    this.skipped = null;
    this.members = [];
    this.table = null;
    this.tableE = null;
    this.failed = false;
    this.restored = silent; // only the page load reopens silently
    if (w.table) return this.openTable(w, mine, silent);
    this.workId = w.id;
    this.title = w.title;
    const multi = w.specimens.length > 1;
    this.specimens = multi
      ? w.specimens.map((s) => ({ info: s.info, own: { ...emptySizes(), ...s.own }, included: s.included })) : [];
    this.view = multi && w.view >= 0 && w.view < w.specimens.length ? w.view : AVERAGE;
    this.file = w.specimens[0].info;
    this.inputs = { ...defaultInputs(), ...w.specimens[0].own, ...w.shared, E_fixed: w.shared.E_fixed ?? null };
    if (multi) this.syncInputs();
    await this.runAnalyze();
    const err = this.error as ErrorField | null;
    if (this.workId === w.id && (err?.field === 'file' || err?.field === 'read')) this.notOpened(w, err, silent);
  }

  private async openTable(w: Work, mine: number, silent: boolean): Promise<void> {
    this.busy = true;
    let table: TableInfo;
    try {
      table = await api.getTable(w.specimens[0].info.file_id);
    } catch (e) {
      if (mine !== this.loadSeq) return;
      const err = toError(e);
      this.busy = false;
      this.notOpened(w, err, silent);
      return;
    }
    if (mine !== this.loadSeq) return;
    this.clear();
    this.workId = w.id;
    this.title = w.title;
    this.restored = silent;
    this.table = table;
    this.tableE = w.table!.E;
    this.inputs = { ...defaultInputs(), ...w.specimens[0].own, ...w.shared, E_fixed: null };
    this.remember();
  }

  /**
   * The empty screen after a work that did not open. The page load says nothing and keeps the work (the next start
   * tries again); opened by hand, a work whose file the server no longer has leaves the list.
   */
  private notOpened(w: Work, err: ErrorField, silent: boolean) {
    this.clear();
    if (silent) return;
    if (err.field !== 'file') { this.error = err; return; }
    works.dropWork(this.kv, w.id);
    works.clearCurrent(this.kv);
    this.recent = works.listWorks(this.kv);
    this.notice = `"${works.workLabel(w).title}" açılamadı: dosyası artık yok, tekrar yükle.`;
  }

  /** On page load: reopens the newest work (unless "Boş hâle dön" was the last thing done); a work whose file is gone just leaves the empty screen. */
  async restore(): Promise<void> {
    const w = works.currentWork(this.kv) ?? (works.startedEmpty(this.kv) ? null : this.recent[0] ?? null);
    if (!w || this.hasWork) return;
    await this.open(w.id, true);
  }

  reset() {
    works.clearCurrent(this.kv);
    this.clear();
  }

  /** The empty screen, without touching the saved works. */
  private clear() {
    this.workId = null;
    this.title = '';
    this.notice = null;
    this.clearTimer();
    this.seq++;
    this.loadSeq++;
    this.file = null;
    this.table = null;
    this.tableE = null;
    this.restored = false;
    this.specimens = [];
    this.members = [];
    this.view = AVERAGE;
    this.skipped = null;
    this.result = null;
    this.error = null;
    this.failed = false;
    this.busy = false;
    this.pending = false;
    this.inputs = defaultInputs();
  }

  private clearTimer() {
    if (this.timer) clearTimeout(this.timer);
    this.timer = null;
  }
}

export const material = new AppState();
