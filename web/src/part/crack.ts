/** Kırık dedektifi: which directions of the load pull hardest at the place where the part broke, and how a crack would run
 *  there. A crack opens where the material is pulled, not where it is pressed, however high the stress there is. Everything comes from the solved loads of live.ts. Directions are the file's, points the stage's. */
import { BufferAttribute, BufferGeometry, DoubleSide, Mesh, MeshBasicMaterial, Raycaster, Triangle, Vector3 } from 'three';
import { highest, shares, unit, type Dot, type LiveData, type Way } from './live';
import { turned } from './shape';

/** as a share of the diagonal: what counts as the tapped place, and how far apart two places are */
const PLACE = 0.032, APART = 0.13;
/** beside a fixed face, as AWAY of simlink/part/template.py: the stress there is no real value */
const AWAY = 0.04;
/** a part that is pulled less than this share of its highest stress is only pressed: it bends or buckles, no crack opens */
const PULLED = 0.1;
/** a place that is pulled less than this share of what the opposite load does there is pressed */
const PRESSED = 0.3;
/** a direction explains the break; it may have to do with it */
export const FITS = 0.9, NEAR = 0.6;
export const opposite = ([x, y, z]: Way): Way => [-x, -y, -z];
const dot = (a: Way, b: Way) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

/** Stress of `N` newtons along `dir` at point i: xx, yy, zz, xy, yz, xz */
export function tensor(d: LiveData, i: number, dir: Way): number[] {
  const w = shares(d.pin, dir);
  return [0, 1, 2, 3, 4, 5].map((q) => w.reduce((v, c, j) => v + c * d.s[(6 * j + q) * d.n + i], 0));
}

/** Principal stresses with their directions, the largest pull first (Jacobi). */
export function principal([xx, yy, zz, xy, yz, xz]: number[]): { value: number; way: Way }[] {
  const a = [[xx, xy, xz], [xy, yy, yz], [xz, yz, zz]], v = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
  for (let turn = 0; turn < 12; turn++) for (const [p, q] of [[0, 1], [0, 2], [1, 2]]) {
    if (!a[p][q]) continue;
    const r = (a[q][q] - a[p][p]) / (2 * a[p][q]), t = (r < 0 ? -1 : 1) / (Math.abs(r) + Math.hypot(r, 1)), c = 1 / Math.hypot(t, 1), s = t * c;
    for (let k = 0; k < 3; k++) { const m = a[k][p], n = a[k][q]; a[k][p] = c * m - s * n; a[k][q] = s * m + c * n; }
    for (let k = 0; k < 3; k++) { const m = a[p][k], n = a[q][k]; a[p][k] = c * m - s * n; a[q][k] = s * m + c * n; }
    for (let k = 0; k < 3; k++) { const m = v[k][p], n = v[k][q]; v[k][p] = c * m - s * n; v[k][q] = s * m + c * n; }
  }
  return [0, 1, 2].map((k) => ({ value: a[k][k], way: unit([v[0][k], v[1][k], v[2][k]]) })).sort((m, n) => n.value - m.value);
}

/** The largest pull (first principal stress); below 0 where everything is pressed. */
export function pull(a: number, b: number, c: number, d: number, e: number, f: number): number {
  const q = (a + b + c) / 3, x = a - q, y = b - q, z = c - q, p = Math.sqrt((x * x + y * y + z * z + 2 * (d * d + e * e + f * f)) / 6);
  if (!p) return q;
  const r = (x * (y * z - e * e) - d * (d * z - e * f) + f * (d * e - y * f)) / (2 * p * p * p);
  return q + 2 * p * Math.cos(Math.acos(Math.max(-1, Math.min(1, r))) / 3);
}

/** Where the whole part is pulled the most, away from the fixed faces. */
export class Pulls {
  /** points away from the fixed faces, those that can be pulled the most first */
  private readonly order: Uint32Array;
  /** no direction pulls harder at a point than this */
  private readonly most: Float32Array;
  readonly normals: Float32Array;
  private last = 0;
  constructor(private readonly d: LiveData, diagonal: number) {
    const { n, s, u, points } = d, g = new BufferGeometry(), held: number[] = [];
    g.setAttribute('position', new BufferAttribute(points, 3));
    g.setIndex(new BufferAttribute(d.tris, 1));
    g.computeVertexNormals();
    this.normals = g.getAttribute('normal').array as Float32Array;
    this.most = new Float32Array(n);
    // no sum of the loads is larger than the root of this many times the squares of all of them
    const loads = s.length / (6 * n), times = d.pin ? 4 : 1;
    for (let i = 0; i < n; i++) {
      let sum = 0, still = true;
      for (let k = 0; k < loads; k++) {
        for (let q = 0; q < 6; q++) sum += (q < 3 ? 1 : 2) * s[(6 * k + q) * n + i] ** 2;
        for (let q = 0; q < 3; q++) if (u[3 * (k * n + i) + q]) still = false;
      }
      this.most[i] = Math.sqrt(times * sum);
      if (still) held.push(i); // a fixed face does not move under any of them
    }
    const far = this.away(held, AWAY * diagonal);
    this.order = Uint32Array.from(far.length ? far : Array.from({ length: n }, (_, i) => i)).sort((a, b) => this.most[b] - this.most[a]);
    this.last = this.order[0];
  }
  private away(held: number[], reach: number): number[] {
    const { n, points: p } = this.d, cell = (i: number, x = 0, y = 0, z = 0) => `${Math.floor(p[3 * i] / reach) + x} ${Math.floor(p[3 * i + 1] / reach) + y} ${Math.floor(p[3 * i + 2] / reach) + z}`;
    const cells = new Map<string, number[]>(), out: number[] = [];
    for (const i of held) { const k = cell(i), had = cells.get(k); if (had) had.push(i); else cells.set(k, [i]); }
    const near = (i: number) => { for (let x = -1; x < 2; x++) for (let y = -1; y < 2; y++) for (let z = -1; z < 2; z++) for (const j of cells.get(cell(i, x, y, z)) ?? [])
      if ((p[3 * i] - p[3 * j]) ** 2 + (p[3 * i + 1] - p[3 * j + 1]) ** 2 + (p[3 * i + 2] - p[3 * j + 2]) ** 2 <= reach * reach) return true; return false; };
    for (let i = 0; i < n; i++) if (!near(i)) out.push(i);
    return out;
  }
  at(i: number, dir: Way): number { return this.under(i, shares(this.d.pin, dir)); }
  private under(i: number, w: number[]): number {
    const { s, n } = this.d, c = (q: number) => { let v = 0; for (let j = 0; j < w.length; j++) v += w[j] * s[(6 * j + q) * n + i]; return v; };
    return pull(c(0), c(1), c(2), c(3), c(4), c(5));
  }
  highest(dir: Way): { value: number; point: number } {
    const w = shares(this.d.pin, dir);
    let point = this.last, value = this.under(point, w);
    for (const i of this.order) {
      if (this.most[i] <= value) break;
      const v = this.under(i, w);
      if (v > value) { value = v; point = i; }
    }
    this.last = point;
    return { value, point };
  }
}
const known = new WeakMap<LiveData, Pulls>();
/** made once for a part */
export const pullsOf = (d: LiveData, diagonal: number): Pulls => { let p = known.get(d); if (!p) known.set(d, (p = new Pulls(d, diagonal))); return p; };

export interface Suspect {
  dir: Way;
  /** pull of the place as a share of the highest one: 1, nothing is pulled more */
  match: number;
  /** degrees it can be off and still fit nearly as well */
  wide: number;
}
export interface Findings {
  suspects: Suspect[];
  /** every direction, the way round that pulls the place open, and the other one where it fits too; peak: its match */
  dots: Dot[];
  /** the stress beside a held face, which is no real value */
  edge: boolean;
}

/** One marked place. */
export class Broken {
  /** points of the place, on the tapped side of a thin wall */
  readonly near: number[] = [];
  /** of them, those right at the tap */
  private readonly side: number[];
  private readonly pulls: Pulls;
  /** `foot`: the place on the surface. Its own triangle says which side of a thin wall it is: the nearest point may be on the other one. */
  constructor(readonly d: LiveData, { p: at, n: out, ids }: Pick<Foot, 'p' | 'n' | 'ids'>, diagonal: number, thickness = Infinity) {
    const r = PLACE * diagonal, q = new Vector3(), far = (i: number) => q.fromArray(d.points, 3 * i).distanceTo(at);
    this.pulls = pullsOf(d, diagonal);
    const { normals: m } = this.pulls, tap = ids.reduce((a, b) => (far(b) < far(a) ? b : a)), across = (i: number) => m[3 * i] * out.x + m[3 * i + 1] * out.y + m[3 * i + 2] * out.z < -0.3;
    for (let i = 0; i < d.n; i++) if (far(i) < r && !across(i)) this.near.push(i);
    if (!this.near.length) this.near.push(tap);
    this.side = this.near.filter((i) => far(i) < 0.4 * thickness);
    if (!this.side.length) this.side.push(tap);
  }
  /** not cut at 1: more than that is only found beside a held face */
  private share(dir: Way): number {
    let v = 0;
    for (const i of this.near) v = Math.max(v, this.pulls.at(i, dir));
    return v / (Math.max(this.pulls.highest(dir).value, PULLED * highest(this.d.watch, dir).value) || 1);
  }
  match(dir: Way): number { return Math.min(1, this.share(dir)); }
  /** A crack opens where the material is pulled: of a direction and its opposite, the one that does that here. */
  opening(dir: Way): Way {
    const back = opposite(dir);
    return this.pulled(dir) >= this.pulled(back) ? dir : back;
  }
  /** Hardly pulled in that direction, but in the opposite one. In shear both ways round pull: then neither presses. */
  presses(dir: Way): boolean { return this.pulled(dir) < PRESSED * this.pulled(opposite(dir)); }
  private pulled(w: Way): number { return Math.max(...this.side.map((i) => this.pulls.at(i, w))); }
  /** Up to a better direction near `dir`: a slender part can have a good one between two that were tried. */
  private climb(dir: Way): Way {
    let best = dir, v = this.share(dir);
    for (let step = 0.1; step > 1e-4 && v < 0.995; ) {
      const ways = [0, 1, 2].flatMap((c) => [step, -step].map((q) => unit(best.map((k, i) => k + (i === c ? q : 0))))), all = ways.map((w) => this.share(w)), top = Math.max(...all);
      if (top > v + 1e-6) { v = top; best = ways[all.indexOf(top)]; } else step /= 2;
    }
    return best;
  }
  /** `round`: directions all over a ball, each followed by its opposite (lookRound); `also`: others worth a try */
  find(round: Dot[], also: Way[] = []): Findings {
    let most = 0;
    const all = round.map(({ dir }) => { const s = this.share(dir); most = Math.max(most, s); return { dir, peak: Math.min(1, s) }; });
    const dots = all.filter((q, i) => { const o = all[i ^ 1].peak; return q.peak > o || (q.peak === o && i % 2 === 0) || q.peak >= NEAR; });
    const more = [...also, ...[...all].sort((a, b) => b.peak - a.peak).slice(0, 3).map((q) => this.climb(q.dir))].map((dir) => ({ dir, peak: this.match(dir) }));
    const suspects: Suspect[] = [], tried = [...all, ...more], best = Math.max(...tried.map((q) => q.peak));
    while (suspects.length < 3) {
      const left = tried.filter((q) => q.peak >= 0.7 * best && suspects.every((o) => dot(o.dir, q.dir) < 0.5));
      if (!left.length) break;
      const seed = left.reduce((a, b) => (b.peak > a.peak ? b : a)), alike = left.filter((q) => q.peak >= 0.95 * seed.peak && dot(q.dir, seed.dir) > 0.3);
      let mean = seed.dir; // the middle of those that fit as well
      for (let k = 0; k < 4; k++) mean = unit([0, 1, 2].map((c) => alike.reduce((n, q) => n + q.dir[c] * Math.max(0, dot(q.dir, mean)), 0)));
      const dir = this.match(mean) >= 0.97 * seed.peak ? mean : seed.dir;
      suspects.push({ dir, match: this.match(dir), wide: Math.round((Math.acos(Math.min(1, alike.reduce((n, q) => n + dot(q.dir, dir), 0) / alike.length)) * 180) / Math.PI) });
    }
    // of those that fit alike, the one that needs less load to open a crack is the likelier one
    const tier = ({ match: m }: Suspect) => (m >= FITS ? 2 : m >= NEAR ? 1 : 0); // what is said about the first one hangs on these
    const weight = (q: Suspect) => 1 / Math.max(this.pulls.highest(q.dir).value, 1e-9);
    suspects.sort((a, b) => tier(b) - tier(a) || Math.round(12 * b.match) - Math.round(12 * a.match) || weight(a) - weight(b));
    return { suspects, dots, edge: !!this.d.edge && most > 1.03 };
  }
}

/** Places that are pulled the most in some direction, the most frequent first: where this part can break. */
export function weakPlaces(d: LiveData, round: Dot[], diagonal: number, most = 4): Vector3[] {
  const often = new Map<number, number>(), at = (i: number) => new Vector3().fromArray(d.points, 3 * i);
  for (const { dir } of round) { const p = pullsOf(d, diagonal).highest(dir).point; often.set(p, (often.get(p) ?? 0) + 1); }
  const left = [...often].map(([i, n]) => ({ p: at(i), n })), out: Vector3[] = [];
  const crowd = (p: Vector3) => left.reduce((n, q) => n + (q.p.distanceTo(p) < APART * diagonal ? q.n : 0), 0);
  for (const { p } of left.map((q) => ({ p: q.p, n: 1000 * crowd(q.p) + q.n })).sort((a, b) => b.n - a.n)) {
    if (out.length < most && out.every((q) => q.distanceTo(p) > APART * diagonal)) out.push(p);
  }
  return out;
}

/** A point of the surface: between three points of the solve. */
export interface Foot { p: Vector3; n: Vector3; ids: [number, number, number]; w: Vector3; tri: number }

/** A surface to walk on. */
export class Surface {
  private readonly mesh: Mesh;
  private readonly ray = new Raycaster();
  constructor(private readonly points: Float32Array, private readonly tris: Uint32Array) {
    const g = new BufferGeometry();
    g.setAttribute('position', new BufferAttribute(points, 3));
    g.setIndex(new BufferAttribute(tris, 1));
    this.mesh = new Mesh(g, new MeshBasicMaterial({ side: DoubleSide }));
  }
  private corners(tri: number, t = new Triangle()): Triangle {
    for (const [k, v] of [t.a, t.b, t.c].entries()) v.fromArray(this.points, 3 * this.tris[3 * tri + k]);
    return t;
  }
  private foot(p: Vector3, tri: number): Foot {
    const t = this.corners(tri), w = t.getBarycoord(p, new Vector3()) ?? new Vector3(1, 0, 0);
    return { p, n: t.getNormal(new Vector3()), ids: [this.tris[3 * tri], this.tris[3 * tri + 1], this.tris[3 * tri + 2]], w, tri };
  }
  /** the triangle that is nearest to p */
  at(p: Vector3): Foot {
    const t = new Triangle(), on = new Vector3(), best = p.clone();
    let far = Infinity, tri = 0;
    for (let i = 0; i < this.tris.length / 3; i++) {
      this.corners(i, t).closestPointToPoint(p, on);
      const l = on.distanceToSquared(p);
      if (l < far - 1e-12) { far = l; best.copy(on); tri = i; }
    }
    return this.foot(best, tri);
  }
  /** straight down along n, from a little above p; null: the surface is not there */
  down(p: Vector3, n: Vector3, step: number): Foot | null {
    this.ray.set(p.clone().addScaledVector(n, 1.5 * step), n.clone().negate());
    this.ray.far = 4 * step;
    const hit = this.ray.intersectObject(this.mesh, false)[0];
    if (!hit) return null;
    const foot = this.foot(hit.point, hit.faceIndex!);
    return foot.n.dot(n) > 0.05 ? foot : null;
  }
}
/** `u` (three numbers for every point) at that place */
export const between = (u: ArrayLike<number>, { ids, w }: Pick<Foot, 'ids' | 'w'>): Vector3 =>
  new Vector3(...([0, 1, 2].map((c) => w.x * u[3 * ids[0] + c] + w.y * u[3 * ids[1] + c] + w.z * u[3 * ids[2] + c]) as Way));

/** From a place of the surface on, both ways, square to the largest pull at every step. `lift`: how far that place of the
 *  stage has moved. The marked place is number `middle` of the line. */
export function crackLine(d: LiveData, surface: Surface, from: Foot, dir: Way, diagonal: number, lift: (at: Foot) => Vector3): { line: Vector3[]; middle: number } {
  const step = 0.011 * diagonal, up = 0.004 * diagonal;
  const put = (f: Foot) => f.p.clone().addScaledVector(f.n, up).add(lift(f));
  /** the stress there, from the three points round it */
  const stress = ({ ids, w }: Foot) => { const [a, b, c] = ids.map((i) => tensor(d, i, dir)); return a.map((v, q) => v * w.x + b[q] * w.y + c[q] * w.z); };
  const least = PULLED * principal(stress(from))[0].value;
  const half = (sign: number): Vector3[] => {
    const out: Vector3[] = [];
    let at = from, last: Vector3 | null = null;
    for (let i = 0; i < 13; i++) {
      const [top] = principal(stress(at));
      if (top.value <= 0 || top.value < least) break; // nothing pulls here: a crack does not get this far
      const go = turned(top.way).cross(at.n);
      if (go.length() < 0.2) break; // pulled straight off the surface: no direction to run in
      go.normalize();
      if (last ? go.dot(last) < 0 : sign < 0) go.negate();
      if (last && go.dot(last) < 0.3) break;
      last = go;
      const next = surface.down(at.p.clone().addScaledVector(go, step), at.n, step);
      if (!next) break;
      at = next;
      out.push(put(at));
    }
    return out;
  };
  const back = half(-1).reverse();
  return { line: [...back, put(from), ...half(1)], middle: back.length };
}
