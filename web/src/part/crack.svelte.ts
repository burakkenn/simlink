/** What is on the screen of Kırık dedektifi: the marked place, what may have broken it, and the direction that is looked at. */
import { Vector3 } from 'three';
import * as api from './api';
import { Aimed, AXES, middleOf, same, wayOf } from './aimed.svelte';
import { between, Broken, crackLine, NEAR, opposite, Surface, weakPlaces, type Findings, type Foot } from './crack';
import { decodeLive, highest, liveScene, lookRound, paint, type Dot, type LiveData, type Way } from './live';
import type { PartScene } from './shape';
import { part } from './store.svelte';

const NOTHING: Findings = { suspects: [], dots: [], edge: false };

class Crack extends Aimed {
  state = $state<'none' | 'loading' | 'ready' | 'failed'>('none');
  /** the marked place, on the part as it is without a load */
  spot = $state.raw<Vector3 | null>(null);
  found = $state.raw<Findings>(NOTHING);
  /** which of the suspects; -1: turned by hand */
  chosen = $state(0);
  /** the ball of directions, and the line the crack would run along */
  map = $state(true);
  line = $state(true);
  /** the drawing has changed */
  tick = $state(0);
  #far = false;
  /** chosen from the list: the part turns there once it stands as it will be drawn */
  look = $state.raw<{ at: Vector3; n: Vector3 } | null>(null);
  places = $state.raw<{ at: Vector3; face: number }[]>([]);
  scene: PartScene | null = null;
  /** the middle of the loaded face, on the stage */
  at = new Vector3();
  solved: Way = [0, 0, -1];
  given = 0;
  sy = 0;
  drawn: Vector3[] = [];
  /** the marked place as it is drawn */
  mark = new Vector3();
  #d = $state.raw<LiveData | null>(null);
  #broken = $state.raw<Broken | null>(null);
  #round: Dot[] = [];
  #surface: Surface | null = null;
  #foot: Foot | null = null;
  #key = '';

  /** newtons until it starts to yield somewhere */
  force(dir: Way = this.dir): number { return this.#d ? (this.sy * this.#d.N) / highest(this.#d.watch, dir).value : 0; }
  readonly now = $derived(this.#broken && this.#d ? { match: this.#broken.match(this.dir), force: this.force(this.dir), pressed: this.presses(this.dir) } : null);
  /** the same for the direction that was entered */
  readonly mine = $derived(this.#broken ? this.#broken.match(this.solved) : 0);
  /** the place is pushed together in that direction: its opposite is the one that opens a crack */
  presses(dir: Way): boolean { return !!this.#broken?.presses(dir); }
  /** the entered load pushes the place together, and the one the other way round explains the break */
  readonly reversed = $derived(this.presses(this.solved) && this.#broken!.match(opposite(this.solved)) >= NEAR);
  get best() { return this.found.suspects[0]; }

  async open(): Promise<void> {
    const { liveKey, shape, setup, row } = part, load = setup?.loads[0], face = load && part.face(load.face), sy = row?.say?.yield, key = `${liveKey}|${sy}`;
    if (!liveKey || !shape || !load || !face || !sy || (key === this.#key && this.state !== 'failed')) return;
    this.#key = key;
    this.state = 'loading';
    this.clear();
    try {
      const d = decodeLive(await api.liveData(part.job!.folder!, row.mesh_level ?? 0), shape);
      if (key !== this.#key) return;
      if (liveKey !== part.liveKey) { this.#key = ''; this.state = 'none'; return; } // another part in the meantime
      this.#d = d;
      this.sy = sy;
      this.#round = lookRound(d.watch);
      this.#surface = new Surface(d.points, d.tris);
      const faces = new Surface(shape.position, shape.index);
      this.places = weakPlaces(d, this.#round, shape.diagonal).map((at) => ({ at, face: shape.triFace[faces.at(at).tri] }));
      this.at = middleOf(shape, face);
      this.solved = this.dir = wayOf(load, face);
      this.given = load.value;
      this.scene = liveScene(d);
      this.state = 'ready';
    } catch {
      if (key === this.#key) this.state = 'failed';
    }
  }
  clear(): void {
    this.halt();
    this.spot = this.#broken = null;
    this.found = NOTHING;
    this.look = null;
    this.drawn = [];
    this.tick++;
  }

  /** `p`: a point of the part as it is drawn now */
  tap(p: Vector3): void {
    const d = this.#d;
    if (!d || this.state !== 'ready') return;
    if (!this.spot || !this.scene) { this.put(p); return; }
    const { frames: [{ u }], exaggeration: k } = this.scene, there = new Surface(d.points.map((v, i) => v + k * u[i]), d.tris).at(p);
    this.put(between(d.points, there));
  }
  /** `p`: on the part without a load; `far`: it may be on the side that is not seen */
  put(p: Vector3, far = false): void {
    const { shape, job } = part;
    if (this.state !== 'ready' || !this.#d || !shape || !this.#surface) return;
    this.#foot = this.#surface.at(p);
    const spot = this.#foot.p;
    this.#broken = new Broken(this.#d, this.#foot, shape.diagonal, job?.part?.thickness ?? undefined);
    this.found = this.#broken.find(this.#round, [this.solved, ...Object.values(AXES)]);
    this.spot = spot;
    this.look = null;
    this.#far = far;
    this.pick(0);
  }
  pick(i: number): void {
    this.chosen = i;
    this.turn(this.found.suspects[i].dir);
  }
  override aim(dir: number[]): void { this.chosen = -1; super.aim(dir); }

  draw(still = true): void {
    const d = this.#d, { scene, spot } = this, { shape } = part;
    if (!d || !scene || !spot || !shape || !this.#surface || !this.#foot) return;
    paint(d, scene, this.dir, this.force(), 1);
    scene.max.vonmises = this.sy;
    scene.peak.vonmises = { point: highest(d.watch, this.dir).point, value: this.sy };
    scene.exaggeration = (0.075 * shape.diagonal) / scene.max.deform;
    const { u } = scene.frames[0], lift = (at: Foot) => between(u, at).multiplyScalar(scene.exaggeration);
    this.mark = spot.clone().add(lift(this.#foot));
    this.drawn = still && this.best.match >= NEAR && !this.presses(this.dir) ? crackLine(d, this.#surface, this.#foot, this.dir, shape.diagonal, lift).line : [];
    if (still && this.#far) { this.#far = false; this.look = { at: this.mark.clone().addScaledVector(this.#foot.n, 0.01 * shape.diagonal), n: this.#foot.n }; }
    this.tick++;
  }

  /** Solved in ANSYS with the load that starts to yield. */
  solve(): void { this.rest(); void part.solveLike(this.dir, Number(this.force().toPrecision(3)), part.material!, false, same(this.dir, this.solved)); }
}
export const crack = new Crack();
