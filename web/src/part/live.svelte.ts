/** What is on the screen of Canlı dene: the direction, the size, the material, and what they come to. */
import { Vector3 } from 'three';
import * as api from './api';
import { Aimed, middleOf, same, wayOf } from './aimed.svelte';
import type { PartMaterial } from './api';
import { bestWay, decodeLive, highest, liveScene, lookRound, nice, paint, unit, worstWay, type Dot, type LiveData, type Way } from './live';
import { materialOf, READY } from './material';
import type { PartScene } from './shape';
import { part } from './store.svelte';

class Live extends Aimed {
  state = $state<'none' | 'loading' | 'ready' | 'failed'>('none');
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
  /** the opposite direction does not have the same stresses */
  get oneWay(): boolean { return !!this.#d?.pin; }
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
      this.at = middleOf(shape, face);
      const ready = READY.map(([name, E, nu, sy, rho]): PartMaterial => ({ name, E: Number((E * 1000).toPrecision(9)), nu, sy, rho }));
      this.list = [now, ...ready.filter((m) => !(m.E === now.E && m.nu === now.nu && m.sy === now.sy && m.rho === now.rho))];
      this.mat = 0;
      this.halt();
      this.solved = this.dir = wayOf(load, face);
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

  /** Solved in ANSYS as it is now. */
  solve(): void { this.rest(); void part.solveLike(this.dir, this.force, this.material, this.mat !== 0, same(this.dir, this.solved)); }
}
export const live = new Live();
