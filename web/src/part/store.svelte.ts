/** Everything "Kendi parçan" knows. The specimens' store (lib/store.svelte.ts) knows nothing of the part. */
import { floating, groupsOf, jointsOf, type Group, type Joint } from './bodies';
import { decodeScene } from '../stage/result';
import { lang } from '../lib/i18n.svelte';
import { parseNum } from '../lib/parse';
import { saveBay, type Bay } from '../lib/theme';
import type { MaterialInfo } from '../lib/api';
import * as api from './api';
import type { Change, Dir, Face, PartMaterial, PartStatus, PartView, Setup, Sizes, Unit, Weight } from './api';
import { ACTIVE } from './job';
import { BOXES, boxesOf, materialOf, NOTHING, READY, TEST, write, type Box, type MaterialBoxes } from './material';
import { Range, type Box as RangeOf } from './range.svelte';
import { changed, keyOf, Sizing } from './sizes.svelte';
import { decodePart, onlyOf, onStage, type PartScene, type PartShape } from './shape';
import { whyNot, type Tool, type Why } from './tools';

export type Screen = 'pick' | 'setup' | 'sizes' | 'sweep' | 'bodies' | 'material' | 'result' | 'mesh' | 'live' | 'doctor' | 'crack' | 'many' | 'tool';
export interface LoadBox { face: number; text: string; unit: Unit; dir: Dir; sign: number; way?: number[] | null; /** of a pin in this hole; empty: a tight one */ play?: string }
interface Kept { id: string; fixed: number[]; loads: LoadBox[]; mats: MaterialBoxes[]; loose: [number, number][]; weight?: Weight | null; sizes?: Sizes; range?: RangeOf | null }

const POLL_MS = 500, KEEP = 'simlink-part';
const message = (e: unknown): string => (e instanceof Error ? e.message : String(e));
/** numbers that went through text and back are still the same */
const canon = (s: Setup): string => JSON.stringify([
  [s.material.E, s.material.nu, s.material.sy, s.material.rho].map((v) => (v == null ? null : Number(v.toPrecision(9)))),
  [...s.fixed].sort((a, b) => a - b), [...s.loads].sort((a, b) => a.face - b.face).map((q) => [q.face, Number(q.value.toPrecision(9)), q.unit, q.dir, q.sign, q.dir === 'v' ? q.way!.map((c) => Number(c.toFixed(6))) : null, q.play || null]),
  s.weight ? [s.weight.dir, s.weight.sign] : null,
  (s.materials ?? []).map((m) => [m.E, m.nu, m.sy, m.rho].map((v) => (v == null ? null : Number(v.toPrecision(9))))), (s.loose ?? []).map(String).sort(),
  Object.entries(s.sizes ?? {}).map(([k, v]) => `${k} ${v}`).sort(),
  s.sweep ? [[...s.sweep.keys].sort(), s.sweep.values] : null]);

export class PartState {
  bay = $state<Bay>('ready');
  /** the server has said what it holds */
  started = $state(false);
  screen = $state<Screen>('pick');
  view = $state.raw<PartView | null>(null);
  shape = $state.raw<PartShape | null>(null);
  /** the part as in the file; `view` may have other sizes */
  file = $state.raw<PartView | null>(null);
  fileShape = $state.raw<PartShape | null>(null);
  sizing = new Sizing(() => this.file, (view) => this.#resized(view));
  /** one of the sizes at several values */
  range = new Range(() => this.file, this.sizing);
  /** the size of the range that is on the stage and in the result */
  case = $state(0);
  /** the size whose geometry is on the stage; -1: the part outside the range */
  stands = $state(-1);
  /** faces that new roundings made at that size */
  caseMade = $state.raw<Record<string, string>>({});
  /** the part with the sizes it has outside a range */
  #plain: PartView | null = null;
  #case = 0;
  /** the name of the file on its way */
  opening = $state<string | null>(null);
  /** what went wrong with the last button */
  error = $state<string | null>(null);
  /** a short answer to a tap that changed nothing */
  hint = $state<'fixed' | 'loaded' | null>(null);
  tool = $state<'fix' | 'load'>('fix');
  fixed = $state<number[]>([]);
  loads = $state<LoadBox[]>([]);
  /** null: its own weight is left out */
  weight = $state<Weight | null>(null);
  /** of every row of parts; a file with one part has one */
  mats = $state<MaterialBoxes[]>([structuredClone(NOTHING)]);
  /** the row whose material is on the page */
  at = $state(0);
  /** the row that is lit on the stage; null: all alike */
  group = $state<number | null>(null);
  /** pairs of parts that may part */
  loose = $state<[number, number][]>([]);
  job = $state.raw<PartStatus | null>(null);
  scene = $state.raw<PartScene | null>(null);
  sceneState = $state<'none' | 'loading' | 'ready' | 'failed'>('none');
  kind = $state<'vonmises' | 'plastic' | 'deform'>('vonmises');
  /** the result beyond yield is wanted on screen */
  beyond = $state(false);
  /** the share of the load on screen, 0..1; beyond yield its per cent, and from 100 to 200 it is let go */
  amount = $state(1);
  #poll: ReturnType<typeof setTimeout> | null = null;
  #sceneOf = '';
  #opened = 0;

  face(id: number): Face | undefined { return this.view?.faces.find((f) => f.id === id); }
  get busy(): boolean { return !!this.job && ACTIVE.includes(this.job.state); }
  /** the last solve, when it is of the part on screen or still going on */
  get about() { return this.busy || this.job?.part?.id === this.view?.id ? this.job : null; }
  /** values of the result that still moved on the last mesh */
  get moving(): { stress: boolean; shift: boolean } { return this.movingOf(this.row); }
  movingOf(row: NonNullable<PartState['row']> | null): { stress: boolean; shift: boolean } {
    const last = (row?.mesh ?? []).filter((m) => !m.failed).slice(-2).map((m) => m.local?.u_max);
    const [a, b] = last;
    return { stress: !row?.say?.settled, shift: a == null || b == null || (a !== b && Math.abs(b - a) > 0.02 * Math.abs(a)) };
  }
  get mat(): MaterialBoxes { return this.mats[this.at]; }
  set mat(m: MaterialBoxes) { this.mats[this.at] = m; }
  get material() { return materialOf(this.mat); }
  materialOf(row: number) { return materialOf(this.mats[row]); }

  // ---------------------------------------------------------------- an assembly
  groups = $derived<Group[]>(groupsOf(this.view?.bodies ?? []));
  joints = $derived<Joint[]>(this.view ? jointsOf(this.view, this.groups) : []);
  get many(): boolean { return (this.view?.bodies?.length ?? 1) > 1; }
  /** the row a face belongs to */
  groupOf(face: number): number { return this.groups.findIndex((g) => g.ids.includes(this.face(face)?.body ?? 1)); }
  bodyOf(face: Face) { return this.many ? this.view!.bodies!.find((b) => b.id === face.body) : undefined; }
  light(row: number): void { this.group = this.group === row ? null : row; }
  editMaterial(row: number): void { this.at = row; this.go('material'); }
  /** whether the parts of a joint may part */
  parts(joint: number): boolean { return this.joints[joint].pairs.every((p) => this.loose.some((q) => String(q) === String(p))); }
  setJoint(joint: number, may: boolean): void {
    const mine = this.joints[joint].pairs.map(String);
    this.loose = [...this.loose.filter((q) => !mine.includes(String(q))), ...(may ? this.joints[joint].pairs : [])];
  }
  get floating() { return this.many && this.fixed.length ? floating(this.view!, this.fixed, this.loose) : []; }
  /** the scene with only the parts of the lit row coloured */
  shown = $derived.by(() => {
    const { scene, many, view, row } = this, ids = this.group === null ? null : this.groups[this.group]?.ids ?? null;
    if (!scene?.group || !many || !view) return scene;
    return onlyOf(scene, ids, row?.say?.body ?? 1);
  });
  /** grams, of the part as in the file */
  get fileMass(): number | null { const rho = this.material?.rho; return this.file && rho ? this.file.volume * rho / 1000 : null; }
  /** grams; null: no density */
  get mass(): number | null {
    const { view } = this;
    if (!view) return null;
    const rows = this.many ? this.groups.map((g, i) => [g.ids.reduce((v, id) => v + view.bodies![id - 1].volume, 0), this.materialOf(i)?.rho ?? 0]) : [[view.volume, this.material?.rho ?? 0]];
    return rows.every(([, rho]) => rho) ? rows.reduce((m, [v, rho]) => m + v * rho, 0) / 1000 : null;
  }

  /** Why Çöz cannot be pressed */
  get missing(): 'material' | 'fix' | 'load' | 'value' | 'density' | 'floating' | 'range' | 'play' | null {
    if (this.mats.some((m) => !materialOf(m))) return 'material';
    if (this.range.bad) return 'range';
    if (!this.fixed.length) return 'fix';
    if (!this.loads.length && !this.weight) return 'load';
    if (this.loads.some((q) => !((parseNum(q.text) ?? 0) > 0))) return 'value';
    if (this.loads.some((q) => this.playOf(q) === null)) return 'play';
    if (this.floating.length) return 'floating';
    return this.weight && this.mats.some((m) => !materialOf(m)!.rho) ? 'density' : null;
  }
  /** mm; 0: a tight pin or none; null: what is written cannot be one. As Setup.problem of simlink/part/template.py */
  playOf(q: LoadBox): number | null {
    const face = this.face(q.face);
    if (q.unit !== 'N' || face?.kind !== 'hole' || !q.play?.trim()) return 0;
    const v = parseNum(q.play);
    return v !== undefined && v !== null && v >= 0 && v <= 0.15 * face.dims[0] ? v : null;
  }
  get setup(): Setup | null {
    if (this.missing) return null;
    const of = this.many ? this.view!.bodies!.map((b) => this.materialOf(this.groups.findIndex((g) => g.ids.includes(b.id)))!) : [];
    return { sizes: { ...this.sizing.put }, sweep: this.range.sweep, material: of[0] ?? materialOf(this.mats[0])!, materials: of, loose: this.loose.map((p) => [...p]), fixed: [...this.fixed], weight: this.weight && { ...this.weight },
      loads: this.loads.map((q) => ({ face: q.face, value: parseNum(q.text)!, unit: q.unit, dir: q.dir, sign: q.sign, ...(q.dir === 'v' ? { way: [...q.way!] } : {}), ...(this.playOf(q) ? { play: this.playOf(q) } : {}) })) };
  }

  /** the solved case of the part on screen, also when something was changed since */
  get #solved() {
    const j = this.job;
    return j?.part && j.part.id === this.view?.id && j.rows.some((r) => r.status === 'tamam') ? j.rows : null;
  }
  get #rows() {
    const { setup } = this;
    return this.#solved && setup && canon(setup) === canon(this.job!.part!.setup) ? this.#solved : null;
  }
  /** the results of a range, while they still belong to what is chosen; not all of them may be solved */
  get swept() { return this.range.box ? this.#rows : null; }
  /** where the result is shown; null: there is none */
  get resultScreen(): 'result' | 'sweep' | null { return !this.#rows ? null : this.range.box ? 'sweep' : 'result'; }
  /** its result, while it still belongs to what is chosen */
  get row() {
    const row = this.#rows?.[this.range.box ? this.case : 0];
    return row?.status === 'tamam' ? row : null;
  }

  /** the result beyond yield, while it is what the result screen shows */
  get past() { return this.beyond && this.row ? this.job?.beyond ?? null : null; }
  /** `amount` under the whole load */
  get full(): number { return this.past?.top ?? 1; }
  showBeyond(on: boolean): void {
    this.beyond = on;
    this.kind = on ? 'plastic' : 'vonmises';
    this.#dropScene();
    this.amount = this.full;
  }
  async solveBeyond(): Promise<void> {
    this.error = null;
    try {
      this.job = await api.beyondPart(this.job!.folder!);
      this.#again();
    } catch (e) {
      this.error = message(e);
    }
  }

  // ---------------------------------------------------------------- the four tools
  /** the one the 'tool' screen is about: it has not worked on this part yet, or cannot */
  extra = $state<Tool>('live');
  /** the one the three directions are solved for */
  #turning = $state<'live' | 'crack'>('live');
  whyNot(tool: Tool): Why | null {
    return whyNot(tool, { bodies: this.many, range: !!this.range.box, loads: this.loads.map((q) => q.unit), weight: !!this.weight, play: this.loads.some((q) => !!this.playOf(q)), yields: !!this.row?.say?.yield });
  }
  /** the one ANSYS is working for */
  get working(): Tool | null {
    const mode = this.busy ? this.job?.mode : null;
    return mode === 'doctor' || mode === 'many' ? mode : mode === 'live' ? this.#turning : null;
  }
  openTool(tool: Tool): void {
    if (this.past) this.showBeyond(false); // they all start from the result up to yield
    const ready = { live: this.liveKey, crack: this.crackKey, doctor: this.doctorKey, many: this.manyKey }[tool];
    if (!ready) this.extra = tool;
    this.go(ready ? tool : 'tool');
  }

  // ---------------------------------------------------------------- Canlı dene
  /** simlink/part/live.py, problem: one part, one force and nothing else */
  get liveFits(): boolean { return !this.many && !this.range.box && !this.weight && this.loads.length === 1 && this.loads[0].unit === 'N' && this.playOf(this.loads[0]) === 0; }
  /** changes when other data is wanted; '': the mesh on screen was not solved in every direction */
  get liveKey(): string { const { job, row } = this; return row && this.liveFits && job?.live && job.live.level === (row.mesh_level ?? 0) ? `${job.folder}|${job.live.level}` : ''; }
  /** changes when other data is wanted; '': the detective needs the same three directions, and the yield stress */
  get crackKey(): string { return this.row?.say?.yield ? this.liveKey : ''; }
  /** The three directions for the tool whose page is open. */
  async tryLive(): Promise<void> {
    this.#turning = this.extra === 'crack' ? 'crack' : 'live';
    this.error = null;
    try {
      this.job = await api.livePart(this.job!.folder!);
      this.#again();
    } catch (e) {
      this.error = message(e);
    }
  }
  /** The part once more, with the force and the material of Canlı dene. */
  async solveLike(way: number[], force: number, m: PartMaterial, other: boolean, same: boolean): Promise<void> {
    const comma = lang() === 'tr', axis = way.findIndex((c) => Math.abs(c) > 1 - 1e-9), text = write(force, comma);
    this.loads = this.loads.map((q) => ({ ...q, text: parseNum(q.text) === force ? q.text : text,
      ...(same ? {} : axis < 0 ? { dir: 'v' as const, sign: 1, way: way.map((c) => Number(c.toFixed(6))) } : { dir: (['X', 'Y', 'Z'] as const)[axis], sign: Math.sign(way[axis]), way: null }) }));
    if (other) this.mat = boxesOf(m, comma);
    this.go('setup');
    await this.run();
  }

  // ---------------------------------------------------------------- Parça doktoru
  /** simlink/part/doctor.py, problem: one part with a yield stress */
  get doctorFits(): boolean { return !this.many && !this.range.box && !!this.row?.say?.yield; }
  /** changes when other data is wanted; '': it has not looked at the result on screen */
  get doctorKey(): string { const { job, row } = this; return row && this.doctorFits && job?.doctor && job.doctor.s === row.outputs.s_watch ? `${job.folder}|${job.doctor.stamp}` : ''; }
  async askDoctor(again = false, keep: Change['what'][] = []): Promise<void> {
    if (this.doctorKey && !again) { this.go('doctor'); return; }
    this.error = null;
    try {
      this.job = await api.doctorPart(this.job!.folder!, keep);
      if (again) { this.extra = 'doctor'; this.go('tool'); }
      this.#again();
    } catch (e) {
      this.error = message(e);
    }
  }
  // ---------------------------------------------------------------- 1000 parça
  /** simlink/part/many.py, problem: one part with a yield stress, under loads that grow together */
  get manyFits(): boolean { return this.doctorFits && !this.weight && !this.loads.some((q) => !!this.playOf(q)); }
  /** changes with the result it is about; '': it cannot be shown */
  get manyKey(): string { const { job, row } = this; return row && this.manyFits ? `${job!.folder}|${row.outputs.s_watch}` : ''; }
  /** '': ANSYS has not looked at the sizes of the result on screen */
  get sizesKey(): string { const { job, row } = this; return this.manyKey && job?.many && job.many.s === row!.outputs.s_watch ? `${job.folder}|${job.many.stamp}` : ''; }
  async solveSizes(): Promise<void> {
    this.error = null;
    try {
      this.job = await api.manyPart(this.job!.folder!);
      this.#again();
    } catch (e) {
      this.error = message(e);
    }
  }
  /** These sizes are put on the part; the page of the sizes says what changed and can take it back. */
  async useSizes(sizes: Sizes): Promise<void> {
    this.go('sizes');
    await this.sizing.load(changed(this.file, sizes));
  }

  // ---------------------------------------------------------------- start
  async init(bay: Bay): Promise<void> {
    this.bay = bay;
    await this.#restore();
    this.started = true;
  }
  async #restore(): Promise<void> {
    await this.refresh();
    let kept: Kept | null = null;
    try { // the page was loaded again: what was on it is newer than the last solve
      kept = JSON.parse(sessionStorage.getItem(KEEP) ?? 'null') as Kept | null;
    } catch { /* nothing kept */ }
    const about = this.job?.part;
    if (kept && !(this.busy && about?.id !== kept.id) && await this.#take(kept.id)) {
      this.fixed = kept.fixed;
      this.loads = kept.loads;
      this.weight = kept.weight ?? null;
      if (kept.mats?.length === this.mats.length) { this.mats = kept.mats; this.loose = kept.loose ?? []; }
      if (kept.sizes && Object.keys(kept.sizes).length) await this.sizing.load(kept.sizes);
      this.range.box = kept.range ?? null;
    } else if (about && await this.#take(about.id)) await this.#fill(about.setup);
    else return;
    this.#first();
    this.go(this.resultScreen ?? 'setup');
  }
  keep(): void {
    try {
      if (this.view) sessionStorage.setItem(KEEP, JSON.stringify({ id: this.view.id, fixed: this.fixed, loads: this.loads, mats: this.mats, loose: this.loose, weight: this.weight, sizes: this.sizing.put, range: this.range.box } satisfies Kept));
    } catch { /* a reload starts empty */ }
  }
  async #take(id: string): Promise<boolean> {
    const asked = ++this.#opened;
    try {
      const view = await api.viewPart(id);
      if (asked !== this.#opened) return false;
      this.#show(view);
      return true;
    } catch {
      return false; // SimLink started again meanwhile
    }
  }
  /** other sizes were put on the part; what stood on a face that is gone goes with it */
  #resized(view: PartView): void {
    this.shape = decodePart(view, this.screen === 'sizes' ? this.file! : view);
    this.view = this.#plain = view;
    this.stands = -1;
    const there = new Set(view.faces.map((f) => f.id));
    if (this.fixed.some((f) => !there.has(f))) this.fixed = this.fixed.filter((f) => there.has(f));
    if (this.loads.some((q) => !there.has(q.face))) this.loads = this.loads.filter((q) => there.has(q.face));
  }
  #show(view: PartView): void {
    this.shape = this.fileShape = decodePart(view);
    this.view = this.file = this.#plain = view;
    this.stands = -1;
    this.#case++;
    this.sizing.clear();
    this.range.clear();
    this.case = 0;
    this.group = null;
    this.loose = [];
    this.at = 0;
    const rows = Math.max(1, this.groups.length); // the material of a single part stays for the next file
    if (rows > 1 || this.mats.length > 1) this.mats = Array.from({ length: rows }, () => structuredClone(NOTHING));
    this.fixed = [];
    this.loads = [];
    this.weight = null;
    this.tool = 'fix';
    this.hint = this.error = null;
    this.#elastic();
  }
  async #fill(s: Setup): Promise<void> {
    const comma = lang() === 'tr';
    if (s.sizes && Object.keys(s.sizes).length) await this.sizing.load(s.sizes);
    this.range.from(s.sweep);
    this.fixed = [...s.fixed];
    this.weight = s.weight ? { ...s.weight } : null;
    this.loads = s.loads.map((q) => ({ face: q.face, text: write(q.value, comma, 10), unit: q.unit, dir: q.dir, sign: q.sign, ...(q.dir === 'v' ? { way: q.way } : {}), ...(q.play ? { play: write(q.play, comma, 10) } : {}) }));
    this.mats = this.many && s.materials?.length ? this.groups.map((g) => boxesOf(s.materials![g.ids[0] - 1], comma)) : this.mats.length > 1 ? this.mats : [boxesOf(s.material, comma)];
    this.loose = (s.loose ?? []).map(([a, b]) => [a, b]);
  }

  setBay(bay: Bay): void {
    if (bay === this.bay) return;
    this.bay = bay;
    void saveBay(bay);
  }
  go(screen: Screen): void {
    if (this.view && (screen === 'sizes') !== (this.screen === 'sizes')) {
      this.sizing.leave();
      this.shape = decodePart(this.view, screen === 'sizes' ? this.file! : this.view);
    }
    const ofCase = (q: Screen) => q === 'sweep' || q === 'result' || q === 'mesh' || q === 'tool';
    if (!ofCase(screen)) { this.#case++; this.stands = -1; } // a size still on its way comes too late
    if (ofCase(this.screen) && !ofCase(screen) && this.#plain && this.view !== this.#plain) {
      this.view = this.#plain;
      this.shape = decodePart(this.view, screen === 'sizes' ? this.file! : this.view);
    }
    if (screen === 'result' && this.screen !== 'mesh') this.amount = this.full;
    if (screen === 'live' || screen === 'doctor' || screen === 'crack') this.amount = 1;
    this.screen = screen;
    if ((screen === 'sweep' || (ofCase(screen) && this.swept)) && this.stands !== this.case) void this.showCase(this.case);
    this.group = null;
    this.hint = null;
    if (screen !== 'mesh') this.error = null;
  }
  /** The part comes on the stage at the i-th size of the range. */
  async showCase(i: number): Promise<void> {
    const file = this.file, plain = this.#plain, v = this.range.steps[i], asked = ++this.#case, before = this.stands;
    if (!file || !plain || v === undefined) return;
    if (i !== this.case) { this.case = i; this.#dropScene(); }
    this.error = null;
    try {
      const { edges: _, made, ...view } = await api.partSizes(file.id, this.range.sizes(v));
      if (asked !== this.#case) return;
      this.caseMade = made;
      this.stands = i;
      this.view = view;
      this.shape = decodePart(view, plain);
    } catch (e) {
      if (asked !== this.#case) return;
      if (before >= 0) this.case = before; // what is chosen is always what stands there
      this.error = message(e);
    }
  }
  /** The size on the stage is kept, the range is over. */
  async useCase(): Promise<void> {
    const v = this.range.steps[this.case], key = this.range.box?.keys[0];
    if (v === undefined || !key) return;
    const sizes = changed(this.file, this.range.sizes(v));
    this.range.clear();
    this.go('sizes');
    if (await this.sizing.load(sizes) && this.screen === 'sizes') this.sizing.pick(key);
  }
  /** the first size that was solved */
  #first(): void { this.case = Math.max(0, this.job?.rows.findIndex((r) => r.status === 'tamam') ?? 0); }
  undoAllSizes(): void { this.range.clear(); this.sizing.undoAll(); }

  /** Escape. False: nothing to go back to. */
  back(): boolean {
    if (this.screen === 'result' && this.past) { this.showBeyond(false); return true; }
    const to = ({ setup: 'pick', sizes: 'setup', sweep: 'setup', bodies: 'setup', material: this.many ? 'bodies' : 'setup', result: this.swept ? 'sweep' : 'setup', mesh: 'result', live: 'result', crack: 'result', many: 'result', doctor: 'result', tool: 'result', pick: null } as const)[this.screen];
    if (to) this.go(to);
    return !!to;
  }

  // ---------------------------------------------------------------- the file and its faces
  async open(file: File): Promise<void> {
    if (this.opening) return;
    this.error = null;
    this.opening = file.name;
    const asked = ++this.#opened;
    try {
      const view = await api.openPart(file);
      if (asked !== this.#opened) return;
      this.#show(view);
      this.go('setup');
    } catch (e) {
      if (asked === this.#opened) this.error = message(e);
    } finally {
      this.opening = null;
    }
  }

  /** A tap: chooses the face for the tool in hand, or gives it back. */
  tap(id: number): void {
    if (this.screen === 'sizes') { const key = keyOf(id, this.sizing.made); this.sizing.pick(key, this.range.all(key)); return; }
    const face = this.face(id);
    if (face && this.screen === 'bodies') { this.light(this.groupOf(id)); return; }
    if (!face || this.busy || this.screen !== 'setup') return;
    this.hint = null;
    const isFixed = this.fixed.includes(id), isLoaded = this.loads.some((q) => q.face === id);
    if (this.tool === 'fix') {
      if (isLoaded) this.hint = 'loaded';
      else this.fixed = isFixed ? this.fixed.filter((f) => f !== id) : [...this.fixed, id];
    } else if (isFixed) this.hint = 'fixed';
    else if (isLoaded) this.remove(id);
    else this.loads = [...this.loads, { face: id, text: '500', unit: 'N', dir: face.normal ? 'n' : 'Z', sign: face.normal ? 1 : -1 }];
  }
  remove(id: number): void {
    this.fixed = this.fixed.filter((f) => f !== id);
    this.loads = this.loads.filter((q) => q.face !== id);
    this.hint = null;
  }
  setLoad(id: number, change: Partial<LoadBox>): void {
    this.loads = this.loads.map((q) => {
      if (q.face !== id) return q;
      const next = { ...q, ...change };
      if (change.unit && change.unit !== q.unit) { // a pressure is always square to the face
        next.text = change.unit === 'MPa' ? '1' : '500';
        next.dir = change.unit === 'MPa' || this.face(id)?.normal ? 'n' : 'Z';
        next.sign = next.dir === 'Z' ? -1 : 1;
      } else if (change.dir && change.dir !== q.dir) next.sign = change.dir === 'Z' ? -1 : 1;
      return next;
    });
  }

  // ---------------------------------------------------------------- material
  choose(name: string, test: MaterialInfo | null): void {
    const comma = lang() === 'tr', list = READY.find(([n]) => n === name);
    const values = list ? list.slice(1) as number[] : name === TEST && test ? [test.E / 1000, test.nu, test.yield_stress, null] : null;
    if (values) this.mat = { from: name, own: false, text: Object.fromEntries(BOXES.map((b, i) => [b, write(values[i], comma)])) as Record<Box, string> };
  }
  type(box: Box, text: string): void { this.mat = { ...this.mat, own: this.mat.own || !(this.mat.from === TEST && box === 'rho'), text: { ...this.mat.text, [box]: text } }; }

  // ---------------------------------------------------------------- solving
  async run(): Promise<void> {
    const { setup, view } = this;
    if (!setup || !view || this.busy || this.sizing.busy || this.range.checking) return;
    this.error = null;
    try {
      this.job = await api.runPart(view.id, setup);
      this.#elastic();
      this.#again();
    } catch (e) {
      this.error = message(e);
    }
  }
  async stop(): Promise<void> {
    try {
      await api.stopPart();
      if (this.job) this.job = { ...this.job, stopping: true };
    } catch (e) {
      this.error = message(e);
    }
  }
  async refine(): Promise<void> {
    this.error = null;
    try {
      this.job = await api.refinePart();
      this.#again();
    } catch (e) {
      this.error = message(e);
    }
  }
  async refresh(): Promise<void> {
    const was = this.busy;
    try {
      this.job = await api.partStatus();
    } catch (e) {
      if (was) { this.error = message(e); this.#again(); }
      return;
    }
    if (this.busy) { this.#again(); return; }
    if (was && this.job.mode === 'beyond' && this.job.beyond && this.job.state === 'bitti' && this.row && (this.screen === 'result' || this.screen === 'setup')) this.showBeyond(true);
    if (was && this.job.mode === 'live' && this.job.state === 'bitti' && this.liveKey && (this.screen === 'result' || (this.screen === 'tool' && this.extra !== 'doctor' && this.extra !== 'many'))) this.openTool(this.screen === 'tool' ? this.extra : this.#turning);
    if (was && this.job.mode === 'doctor' && this.job.state === 'bitti' && this.doctorKey && (this.screen === 'result' || (this.screen === 'tool' && this.extra === 'doctor'))) this.go('doctor');
    if (was && this.job.mode === 'solve') this.#first();
    if (was && this.screen === 'setup' && this.resultScreen) this.go(this.resultScreen); // not away from another screen
  }
  #again(): void {
    if (this.#poll) clearTimeout(this.#poll);
    this.#poll = setTimeout(() => { this.#poll = null; void this.refresh(); }, POLL_MS);
  }

  /** The run from Geçmiş comes on screen with its part and everything that was chosen. True: it is open. */
  async openRun(folder: string): Promise<string | null> {
    try {
      const job = await api.openPartRun(folder);
      if (!job.part || !await this.#take(job.part.id)) return 'Bu çalışmanın dosyaları eksik ya da bozuk; açılamadı.';
      this.job = job;
      this.#elastic();
      await this.#fill(job.part.setup);
      this.#first();
      this.go(this.resultScreen ?? 'setup');
      this.setBay('own');
      return null;
    } catch (e) {
      return message(e);
    }
  }

  // ---------------------------------------------------------------- the colours
  /** changes when another 3D file is wanted */
  get sceneKey(): string { return this.job?.folder && (!this.range.box || this.stands === this.case) && (this.past || this.row?.scene) ? `${this.job.folder}|${this.past ? 'beyond' : `${this.row!.mesh_level ?? 0}|${this.range.box ? this.case : 0}`}` : ''; }
  async loadScene(): Promise<void> {
    const key = this.sceneKey, { shape } = this;
    if (this.row && !key) this.#dropScene(); // solved, but its 3D file could not be made
    if (!key || !shape || (key === this.#sceneOf && this.sceneState !== 'failed')) return;
    this.#sceneOf = key;
    this.sceneState = 'loading';
    try {
      const scene = onStage(decodeScene(await (this.past ? api.beyondScene(this.job!.folder!) : api.partScene(this.job!.folder!, this.row!.mesh_level ?? 0, this.range.box ? this.case : 0))), shape);
      if (key !== this.#sceneOf) return;
      this.scene = scene;
      this.sceneState = 'ready';
    } catch {
      if (key !== this.#sceneOf) return;
      this.scene = null;
      this.sceneState = 'failed';
    }
  }
  /** back to the result up to yield, before another run comes on screen */
  #elastic(): void {
    this.group = null;
    if (this.beyond || this.kind === 'plastic') this.kind = 'vonmises';
    this.beyond = false;
    this.#dropScene();
  }
  #dropScene(): void {
    this.scene = null;
    this.sceneState = 'none';
    this.#sceneOf = '';
  }
}

export const part = new PartState();
