/** Kırık dedektifi: which directions of the load make the place where the part broke the most stressed one, and how a
 *  crack would run there. Everything comes from the three solved directions of live.ts. Directions are the file's, points the stage's. */
import { BufferAttribute, BufferGeometry, DoubleSide, Mesh, MeshBasicMaterial, Raycaster, Triangle, Vector3 } from 'three';
import { highest, unit, type Dot, type LiveData, type Way } from './live';
import { turned } from './shape';

/** as a share of the diagonal: what counts as the tapped place, and how far apart two places are */
const PLACE = 0.032, APART = 0.13;
/** a direction explains the break; it may have to do with it */
export const FITS = 0.9, NEAR = 0.6;
const dot = (a: Way, b: Way) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

/** Stress of `N` newtons along `dir` at point i: xx, yy, zz, xy, yz, xz */
export function tensor(d: LiveData, i: number, [x, y, z]: Way): number[] {
  return [0, 1, 2, 3, 4, 5].map((q) => x * d.s[q * d.n + i] + y * d.s[(6 + q) * d.n + i] + z * d.s[(12 + q) * d.n + i]);
}
const mises = ([a, b, c, d, e, f]: number[]) => Math.sqrt(0.5 * ((a - b) ** 2 + (b - c) ** 2 + (c - a) ** 2) + 3 * (d * d + e * e + f * f));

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

export interface Suspect {
  dir: Way;
  /** stress of the place as a share of the highest one: 1, nothing is stressed more */
  match: number;
  /** degrees it can be off and still fit nearly as well */
  wide: number;
}
export interface Findings {
  suspects: Suspect[];
  /** every direction, the way round that pulls the place open; peak: its match */
  dots: Dot[];
  /** the stress beside a held face, which is no real value */
  edge: boolean;
}

/** One marked place. */
export class Broken {
  readonly near: number[] = [];
  /** of them, what surely lies on the tapped side of a thin wall */
  private readonly side: number[];
  constructor(readonly d: LiveData, readonly at: Vector3, diagonal: number, thickness = Infinity) {
    const r = PLACE * diagonal, q = new Vector3(), far = (i: number) => q.fromArray(d.points, 3 * i).distanceTo(at);
    for (let i = 0; i < d.n; i++) if (far(i) < r) this.near.push(i);
    if (!this.near.length) this.near.push(nearest(d, at));
    this.side = this.near.filter((i) => far(i) < 0.4 * thickness);
    if (!this.side.length) this.side.push(nearest(d, at));
  }
  private top(ids: number[], dir: Way): { point: number; value: number } {
    let point = ids[0], value = -1;
    for (const i of ids) { const v = mises(tensor(this.d, i, dir)); if (v > value) { value = v; point = i; } }
    return { point, value };
  }
  /** not cut at 1: more than that is only found beside a held face */
  private share(dir: Way): number { return this.top(this.near, dir).value / (highest(this.d.watch, dir).value || 1); }
  match(dir: Way): number { return Math.min(1, this.share(dir)); }
  /** A crack opens where the material is pulled: of a direction and its opposite, the one that does that here. */
  opening(dir: Way): Way {
    const all = principal(tensor(this.d, this.top(this.side, dir).point, dir));
    return all[0].value >= -all[2].value ? dir : [-dir[0], -dir[1], -dir[2]];
  }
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
    const dots = round.filter((_, i) => i % 2 === 0).map(({ dir }) => { const s = this.share(dir); most = Math.max(most, s); return { dir: this.opening(dir), peak: Math.min(1, s) }; });
    const more = [...also, ...[...dots].sort((a, b) => b.peak - a.peak).slice(0, 3).map((q) => this.climb(q.dir))].map((dir) => ({ dir: this.opening(dir), peak: this.match(dir) }));
    const suspects: Suspect[] = [], tried = [...dots, ...more], best = Math.max(...tried.map((q) => q.peak));
    while (suspects.length < 3) {
      const left = tried.filter((q) => q.peak >= 0.7 * best && suspects.every((o) => dot(o.dir, q.dir) < 0.5));
      if (!left.length) break;
      const seed = left.reduce((a, b) => (b.peak > a.peak ? b : a)), alike = left.filter((q) => q.peak >= 0.95 * seed.peak && dot(q.dir, seed.dir) > 0.3);
      let mean = seed.dir; // the middle of those that fit as well
      for (let k = 0; k < 4; k++) mean = unit([0, 1, 2].map((c) => alike.reduce((n, q) => n + q.dir[c] * Math.max(0, dot(q.dir, mean)), 0)));
      const dir = this.match(mean) >= 0.97 * seed.peak && dot(this.opening(mean), mean) > 0 ? mean : seed.dir;
      suspects.push({ dir, match: this.match(dir), wide: Math.round((Math.acos(Math.min(1, alike.reduce((n, q) => n + dot(q.dir, dir), 0) / alike.length)) * 180) / Math.PI) });
    }
    // of those that fit alike, the one that needs less load is the likelier one
    const weight = (q: Suspect) => 1 / highest(this.d.watch, q.dir).value;
    suspects.sort((a, b) => Math.round(12 * b.match) - Math.round(12 * a.match) || weight(a) - weight(b));
    return { suspects, dots, edge: !!this.d.edge && most > 1.03 };
  }
}

export function nearest(d: LiveData, p: Vector3): number {
  let best = 0, far = Infinity;
  for (let i = 0; i < d.n; i++) {
    const l = (d.points[3 * i] - p.x) ** 2 + (d.points[3 * i + 1] - p.y) ** 2 + (d.points[3 * i + 2] - p.z) ** 2;
    if (l < far) { far = l; best = i; }
  }
  return best;
}

/** Places that are the most stressed one in some direction, the most frequent first: where this part can break. */
export function weakPlaces(d: LiveData, round: Dot[], diagonal: number, most = 4): Vector3[] {
  const often = new Map<number, number>(), at = (i: number) => new Vector3().fromArray(d.points, 3 * i);
  for (let i = 0; i < round.length; i += 2) { const p = highest(d.watch, round[i].dir).point; often.set(p, (often.get(p) ?? 0) + 1); }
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
  const half = (sign: number): Vector3[] => {
    const out: Vector3[] = [];
    let at = from, last: Vector3 | null = null;
    for (let i = 0; i < 13; i++) {
      const go = turned(principal(stress(at))[0].way).cross(at.n);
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
