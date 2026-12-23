/** Everything "Kendi parçan" knows. The specimens' store (lib/store.svelte.ts) knows nothing of the part. */
import { decodeScene } from '../stage/result';
import { lang } from '../lib/i18n.svelte';
import { parseNum } from '../lib/parse';
import { saveBay, type Bay } from '../lib/theme';
import type { MaterialInfo } from '../lib/api';
import * as api from './api';
import type { Dir, Face, PartStatus, PartView, Setup, Unit, Weight } from './api';
import { ACTIVE } from './job';
import { BOXES, boxesOf, materialOf, NOTHING, READY, TEST, write, type Box, type MaterialBoxes } from './material';
import { decodePart, onStage, type PartScene, type PartShape } from './shape';

export type Screen = 'pick' | 'setup' | 'material' | 'result' | 'mesh';
export interface LoadBox { face: number; text: string; unit: Unit; dir: Dir; sign: number }
interface Kept { id: string; fixed: number[]; loads: LoadBox[]; mat: MaterialBoxes; weight?: Weight | null }

const POLL_MS = 500, KEEP = 'simlink-part';
const message = (e: unknown): string => (e instanceof Error ? e.message : String(e));
/** numbers that went through text and back are still the same */
const canon = (s: Setup): string => JSON.stringify([
  [s.material.E, s.material.nu, s.material.sy, s.material.rho].map((v) => (v == null ? null : Number(v.toPrecision(9)))),
  [...s.fixed].sort((a, b) => a - b), [...s.loads].sort((a, b) => a.face - b.face).map((q) => [q.face, Number(q.value.toPrecision(9)), q.unit, q.dir, q.sign]),
  s.weight ? [s.weight.dir, s.weight.sign] : null]);

export class PartState {
  bay = $state<Bay>('ready');
  /** the server has said what it holds */
  started = $state(false);
  screen = $state<Screen>('pick');
  view = $state.raw<PartView | null>(null);
  shape = $state.raw<PartShape | null>(null);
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
  mat = $state<MaterialBoxes>(structuredClone(NOTHING));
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
  get moving(): { stress: boolean; shift: boolean } {
    const { row } = this, last = (row?.mesh ?? []).filter((m) => !m.failed).slice(-2).map((m) => m.local?.u_max);
    const [a, b] = last;
    return { stress: !row?.say?.settled, shift: a == null || b == null || (a !== b && Math.abs(b - a) > 0.02 * Math.abs(a)) };
  }
  get material() { return materialOf(this.mat); }
  /** grams; null: no density */
  get mass(): number | null {
    const rho = this.material?.rho;
    return this.view && rho ? (this.view.volume * rho) / 1000 : null;
  }

  /** Why Çöz cannot be pressed */
  get missing(): 'material' | 'fix' | 'load' | 'value' | 'density' | null {
    if (!this.material) return 'material';
    if (!this.fixed.length) return 'fix';
    if (!this.loads.length && !this.weight) return 'load';
    if (this.loads.some((q) => !((parseNum(q.text) ?? 0) > 0))) return 'value';
    return this.weight && !this.material.rho ? 'density' : null;
  }
  get setup(): Setup | null {
    if (this.missing) return null;
    return { material: this.material!, fixed: [...this.fixed], weight: this.weight && { ...this.weight },
      loads: this.loads.map((q) => ({ face: q.face, value: parseNum(q.text)!, unit: q.unit, dir: q.dir, sign: q.sign })) };
  }

  /** the solved case of the part on screen, also when something was changed since */
  get #solved() {
    const j = this.job, row = j?.rows[0];
    return j?.part && j.part.id === this.view?.id && row?.status === 'tamam' ? row : null;
  }
  /** its result, while it still belongs to what is chosen */
  get row() {
    const { setup } = this;
    return this.#solved && setup && canon(setup) === canon(this.job!.part!.setup) ? this.#solved : null;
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
      this.mat = kept.mat;
    } else if (about && await this.#take(about.id)) this.#fill(about.setup);
    else return;
    this.screen = this.row ? 'result' : 'setup';
  }
  keep(): void {
    try {
      if (this.view) sessionStorage.setItem(KEEP, JSON.stringify({ id: this.view.id, fixed: this.fixed, loads: this.loads, mat: this.mat, weight: this.weight } satisfies Kept));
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
  #show(view: PartView): void {
    this.shape = decodePart(view);
    this.view = view;
    this.fixed = [];
    this.loads = [];
    this.weight = null;
    this.tool = 'fix';
    this.hint = this.error = null;
    this.#elastic();
  }
  #fill(s: Setup): void {
    const comma = lang() === 'tr';
    this.fixed = [...s.fixed];
    this.weight = s.weight ? { ...s.weight } : null;
    this.loads = s.loads.map((q) => ({ face: q.face, text: write(q.value, comma, 10), unit: q.unit, dir: q.dir, sign: q.sign }));
    this.mat = boxesOf(s.material, comma);
  }

  setBay(bay: Bay): void {
    if (bay === this.bay) return;
    this.bay = bay;
    void saveBay(bay);
  }
  go(screen: Screen): void {
    if (screen === 'result' && this.screen !== 'mesh') this.amount = this.full;
    this.screen = screen;
    this.hint = null;
    if (screen !== 'mesh') this.error = null;
  }
  /** Escape. False: nothing to go back to. */
  back(): boolean {
    if (this.screen === 'result' && this.past) { this.showBeyond(false); return true; }
    const to = ({ setup: 'pick', material: 'setup', result: 'setup', mesh: 'result', pick: null } as const)[this.screen];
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
    const face = this.face(id);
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
  type(box: Box, text: string): void { this.mat = { ...this.mat, own: true, text: { ...this.mat.text, [box]: text } }; }

  // ---------------------------------------------------------------- solving
  async run(): Promise<void> {
    const { setup, view } = this;
    if (!setup || !view || this.busy) return;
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
    if (was && this.screen === 'setup' && this.row) this.go('result'); // not away from another screen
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
      this.#fill(job.part.setup);
      this.go(this.row ? 'result' : 'setup');
      this.setBay('own');
      return null;
    } catch (e) {
      return message(e);
    }
  }

  // ---------------------------------------------------------------- the colours
  /** changes when another 3D file is wanted */
  get sceneKey(): string { return this.job?.folder && (this.past || this.row?.scene) ? `${this.job.folder}|${this.past ? 'beyond' : this.row!.mesh_level ?? 0}` : ''; }
  async loadScene(): Promise<void> {
    const key = this.sceneKey, { shape } = this;
    if (this.row && !key) this.#dropScene(); // solved, but its 3D file could not be made
    if (!key || !shape || (key === this.#sceneOf && this.sceneState !== 'failed')) return;
    this.#sceneOf = key;
    this.sceneState = 'loading';
    try {
      const scene = onStage(decodeScene(await (this.past ? api.beyondScene(this.job!.folder!) : api.partScene(this.job!.folder!, this.row!.mesh_level ?? 0))), shape);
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
