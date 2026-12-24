/** What is on the screen of Canlı dene: the direction, the size, the material, and what they come to. */
import { Vector3 } from 'three';
import * as api from './api';
import type { PartMaterial } from './api';
import { bestWay, decodeLive, highest, liveScene, lookRound, nice, paint, unit, worstWay, type Dot, type LiveData, type Way } from './live';
import { materialOf, READY } from './material';
import { spots, turned, type PartScene } from './shape';
import { part } from './store.svelte';

const AXES: Record<string, Way> = { X: [1, 0, 0], Y: [0, 1, 0], Z: [0, 0, 1] };
/** closer than 0.003° */
const same = (a: Way, b: Way) => dot(a, b) > 1 - 1e-9;
const dot = (a: Way, b: Way) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

class Live {
  state = $state<'none' | 'loading' | 'ready' | 'failed'>('none');
  dir = $state.raw<Way>([0, 0, -1]);
  force = $state(1000);
  /** which of `list` */
  mat = $state(0);
  list = $state.raw<PartMaterial[]>([]);
  /** the ball of directions is to stay */
  map = $state(false);
  /** the drawing has changed */
  tick = $state(0);
  scene: PartScene | null = null;
  /** the middle of the loaded face, on the stage */
  at = new Vector3();
  dots: Dot[] = [];
  solved: Way = [0, 0, -1];
  worst: Way = [0, 0, 1];
  best: Way = [0, 0, 1];
  most = 1;
  #d = $state.raw<LiveData | null>(null);
  #key = '';
  #warp = 1;
  #frame = 0;
  /** where the load is turning to */
  #to: Way | null = null;

  readonly material = $derived(this.list[this.mat]);
  readonly one = $derived.by(() => {
    const d = this.#d, of = (h: LiveData['edge']) => (h ? highest(h, this.dir) : null);
    return d && { N: d.N, watch: of(d.watch)!, edge: of(d.edge), move: of(d.move)!.value };
  });
  readonly stress = $derived(this.one ? (this.one.watch.value * this.force) / this.one.N : 0);
  /** beside the fixed faces */
  readonly edge = $derived(this.one?.edge ? (this.one.edge.value * this.force) / this.one.N : 0);
  /** newtons until it starts to yield in this direction */
  readonly carries = $derived(this.one && this.material?.sy ? (this.material.sy * this.one.N) / this.one.watch.value : null);
  shift(m: PartMaterial = this.material): number { return this.one && this.#d ? ((this.one.move * this.force) / this.one.N) * (this.#d.E / m.E) : 0; }
  /** the end of the colour scale */
  get top(): number { return this.material.sy ?? (this.stress || 1); }
  /** MPa at this load in another direction */
  stressAt(dir: Way): number { return this.#d ? (highest(this.#d.watch, dir).value * this.force) / this.#d.N : 0; }
  /** what the colour of a direction is its share of: the stress of `N` newtons */
  get share(): number {
    if (!this.#d) return 0;
    return this.material.sy ? this.force / this.#d.N / this.material.sy : 1 / highest(this.#d.watch, this.worst).value;
  }
  /** something is not as it was solved */
  get changed(): boolean { return this.mat !== 0 || !same(this.dir, this.solved); }

  async open(): Promise<void> {
    const key = part.liveKey, { shape, setup } = part, load = setup?.loads[0], face = load && part.face(load.face), now = materialOf(part.mat);
    if (!key || !shape || !setup || !load || !face || !now || (key === this.#key && this.state !== 'failed')) return;
    this.#key = key;
    this.state = 'loading';
    try {
      const d = decodeLive(await api.liveData(part.job!.folder!, part.row!.mesh_level ?? 0), shape);
      if (key !== this.#key) return;
      if (key !== part.liveKey) { this.#key = ''; this.state = 'none'; return; } // another part in the meantime
      this.#d = d;
      this.dots = lookRound(d.watch);
      this.worst = worstWay(d.watch);
      this.best = bestWay(d.watch, this.dots);
      this.at = (face.normal && spots(shape, face, 1)[0]?.at) || turned(face.center.map((c, k) => c - shape.middle[k]));
      const ready = READY.map(([name, E, nu, sy, rho]): PartMaterial => ({ name, E: Number((E * 1000).toPrecision(9)), nu, sy, rho }));
      this.list = [now, ...ready.filter((m) => !(m.E === now.E && m.nu === now.nu && m.sy === now.sy && m.rho === now.rho))];
      this.mat = 0;
      this.solved = this.dir = unit((load.dir === 'v' ? load.way! : load.dir === 'n' ? face.normal!.map((c) => -c) : AXES[load.dir]).map((c) => c * load.sign));
      this.force = load.value;
      this.most = nice(3 * load.value);
      this.#warp = (0.085 * shape.diagonal * d.N) / (highest(d.move, worstWay(d.move)).value * load.value || 1);
      this.map = false;
      this.scene = liveScene(d);
      this.state = 'ready';
      this.draw();
    } catch {
      if (key === this.#key) this.state = 'failed';
    }
  }

  draw(): void {
    const d = this.#d, { scene, one } = this;
    if (!d || !scene || !one) return;
    paint(d, scene, this.dir, this.force, d.E / this.material.E);
    scene.max.vonmises = this.top;
    scene.peak.vonmises = { point: one.watch.point, value: this.stress };
    scene.exaggeration = Math.min(this.#warp, (0.2 * part.shape!.diagonal) / scene.max.deform);
    this.tick++;
  }
  push(force: number): void { this.force = force; this.draw(); }
  choose(mat: number): void { this.mat = mat; this.draw(); }
  aim(dir: number[]): void {
    cancelAnimationFrame(this.#frame);
    this.#to = null;
    this.dir = unit(dir);
    this.draw();
  }
  /** Turns there slowly, so that the colours are seen to flow. `either`: the other way round is as good */
  turn(to: Way, either = false): void {
    const from = this.dir;
    if (either && dot(from, to) < 0) to = [-to[0], -to[1], -to[2]];
    const far = Math.acos(Math.min(1, Math.max(-1, dot(from, to)))), start = performance.now(), long = 220 + 90 * far;
    if (far < 1e-3 || matchMedia('(prefers-reduced-motion: reduce)').matches) { this.aim(to); return; }
    // the part of `to` that is square to `from`; straight back goes over any side
    let side = to.map((c, i) => c - from[i] * dot(from, to));
    if (Math.hypot(...side) < 1e-3) { const flat = Math.abs(from[2]) < 0.9 ? AXES.Z : AXES.X; side = flat.map((c, i) => c - from[i] * dot(from, flat)); }
    const over = unit(side);
    cancelAnimationFrame(this.#frame);
    this.#to = to;
    const go = (now: number) => {
      const q = Math.min(1, Math.max(0, (now - start) / long)), a = far * (q < 0.5 ? 2 * q * q : 1 - 2 * (1 - q) ** 2);
      this.dir = q === 1 ? to : unit(from.map((c, i) => c * Math.cos(a) + over[i] * Math.sin(a)));
      this.draw();
      if (q < 1) this.#frame = requestAnimationFrame(go); else this.#to = null;
    };
    this.#frame = requestAnimationFrame(go);
  }
  /** Shift and the arrow keys, 1 = one press: round the upright axis, or up and down */
  nudge(round: number, up: number): void {
    const step = Math.PI / 36, a = Math.atan2(this.dir[1], this.dir[0]) + round * step, h = Math.min(Math.PI / 2 - 1e-4, Math.max(1e-4 - Math.PI / 2, Math.asin(Math.min(1, Math.max(-1, this.dir[2]))) + up * step));
    this.aim([Math.cos(h) * Math.cos(a), Math.cos(h) * Math.sin(a), Math.sin(h)]);
  }
  /** Nothing moves while the screen is left: a turn is at its end. */
  rest(): void { if (this.#to) this.aim(this.#to); }

  /** Solved in ANSYS as it is now. */
  solve(): void { this.rest(); void part.solveLike(this.dir, this.force, this.material, this.mat !== 0, same(this.dir, this.solved)); }
}
export const live = new Live();
