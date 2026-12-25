/** Canlı dene: canli.json (simlink/part/live.py) and its sums. Stress and movement grow with the load while nothing
 *  yields, so 1000 N along X, Y and Z give every direction and size. A pin in a hole presses on one half of it only, which
 *  takes eight loads and `shares` of the direction instead. Directions are the file's, points the stage's. */
import type { PartScene, PartShape } from './shape';

export type Way = [number, number, number];
/** Two directions across the hole and the one along it */
export type Pin = [Way, Way, Way];
/** The points that are the highest one in some direction: value² = cᵀ M c with c = shares(pin, d); m: the numbers of M of each, in the order of `pairs` */
export interface Highest { at: Uint32Array; m: Float32Array; pin?: Pin }
export interface LiveData {
  n: number;
  /** newtons of every direction, and the stiffness (MPa) it was solved with */
  N: number; E: number;
  pin?: Pin;
  points: Float32Array; tris: Uint32Array;
  /** [load][component][point] and [load][point][axis] */
  s: Float32Array; u: Float32Array;
  watch: Highest;
  /** beside the fixed faces; null: nothing is */
  edge: Highest | null;
  move: Highest;
}
type HighestFile = { at: string; m: string } | null;
export interface LiveFile { v: number; level: number; N: number; E: number; pin?: Pin; n: number; points: string; tris: string; s: string; s_step: number; u: string; u_step: number; watch: HighestFile; edge: HighestFile; move: HighestFile }

/** What each solved load is multiplied by for 1 × the force along `d`; Pin.shares of simlink/part/loads.py */
export function shares(pin: Pin | undefined, d: Way): number[] {
  if (!pin) return d;
  const [x, y, along] = pin.map((e) => e[0] * d[0] + e[1] * d[1] + e[2] * d[2]), s = Math.hypot(x, y), c = s ? x / s : 1, n = s ? y / s : 0;
  const c2 = c * c - n * n, n2 = 2 * c * n;
  return [x, y, along, s, s * c2, s * n2, s * (c2 * c2 - n2 * n2), s * 2 * c2 * n2];
}
/** which numbers of a symmetric k × k matrix are kept, in order; pairs of simlink/part/live.py */
const pairs = (k: number): [number, number][] => (k === 3 ? [[0, 0], [1, 1], [2, 2], [0, 1], [1, 2], [0, 2]]
  : Array.from({ length: k }, (_, i) => Array.from({ length: k - i }, (_, j): [number, number] => [i, i + j])).flat());
const PAIRS = { 3: pairs(3), 8: pairs(8) };

const bytes = (text: string): ArrayBuffer => Uint8Array.from(atob(text), (c) => c.charCodeAt(0)).buffer;

/** Throws on a file that does not add up. */
export function decodeLive(j: LiveFile, shape: PartShape): LiveData {
  const { n, pin } = j, k = pin ? 8 : 3, p = new Float32Array(bytes(j.points)), points = new Float32Array(p.length), tris = new Uint32Array(bytes(j.tris));
  const s = Float32Array.from(new Int16Array(bytes(j.s)), (v) => v * j.s_step), u = Float32Array.from(new Int16Array(bytes(j.u)), (v) => v * j.u_step);
  const of = (h: HighestFile): Highest | null => {
    if (!h) return null;
    const out: Highest = { at: new Uint32Array(bytes(h.at)), m: new Float32Array(bytes(h.m)), pin };
    if (out.m.length !== PAIRS[k].length * out.at.length || out.at.some((i) => i >= n)) throw new Error('live: wrong points');
    return out;
  };
  const watch = of(j.watch), move = of(j.move);
  if (j.v !== (pin ? 2 : 1) || p.length !== 3 * n || s.length !== 6 * k * n || u.length !== 3 * k * n || tris.some((i) => i >= n) || !watch || !move) throw new Error('live: wrong file');
  for (let i = 0; i < p.length; i += 3) { // z up to y up, as shape.ts
    points[i] = p[i] - shape.middle[0]; points[i + 1] = p[i + 2] - shape.middle[2]; points[i + 2] = -(p[i + 1] - shape.middle[1]);
  }
  return { n, N: j.N, E: j.E, pin, points, tris, s, u, watch, edge: of(j.edge), move };
}

/** The highest value in this direction, and the point it is at */
export function highest({ at, m, pin }: Highest, dir: Way): { value: number; point: number } {
  const c = shares(pin, dir), w = PAIRS[pin ? 8 : 3].map(([i, j]) => (i === j ? 1 : 2) * c[i] * c[j]), size = w.length;
  let top = 0, best = 0;
  for (let r = 0, k = 0; k < m.length; r++, k += size) {
    let q = 0;
    for (let i = 0; i < size; i++) q += w[i] * m[k + i];
    if (q > top) { top = q; best = r; }
  }
  return { value: Math.sqrt(top), point: at[best] ?? 0 };
}

/** The direction in which the value gets highest: the eigenvector of the point with the largest eigenvalue; with a pin it is looked for. */
export function worstWay(h: Highest): Way {
  if (h.pin) return climb(h, lookRound(h), 1);
  const { m } = h;
  let top = 0, worst: Way = [0, 0, 1];
  for (let k = 0; k < m.length; k += 6) {
    const [a, b, c, d, e, f] = m.subarray(k, k + 6);
    if (a + b + c <= top * 1.000001) continue; // the sum is never below the largest eigenvalue
    for (const from of [[1, 0, 0], [0, 1, 0], [0, 0, 1]] as Way[]) { // at least one of them is not square to it
      let v = from, l = 0;
      for (let i = 0; i < 60; i++) {
        const w: Way = [a * v[0] + d * v[1] + f * v[2], d * v[0] + b * v[1] + e * v[2], f * v[0] + e * v[1] + c * v[2]];
        l = Math.hypot(...w);
        if (!l) break;
        v = [w[0] / l, w[1] / l, w[2] / l];
      }
      if (l > top) { top = l; worst = v; }
    }
  }
  return worst;
}

export interface Dot { dir: Way; peak: number }
/** Directions all over a ball with the highest value of each, every one followed by its opposite. */
export function lookRound(h: Highest, n = 560): Dot[] {
  const out: Dot[] = [];
  for (let i = 0; i < n / 2; i++) {
    const z = 1 - (2 * i + 1) / n, r = Math.sqrt(1 - z * z), a = i * 2.399963, dir: Way = [r * Math.cos(a), r * Math.sin(a), z], peak = highest(h, dir).value;
    const back: Way = [-dir[0], -dir[1], -z];
    out.push({ dir, peak }, { dir: back, peak: h.pin ? highest(h, back).value : peak });
  }
  return out;
}
/** The direction in which the highest value is lowest, from the best of `dots` on */
export const bestWay = (h: Highest, dots: Dot[]): Way => climb(h, dots, -1);
/** From the highest (1) or lowest (-1) of `dots` on to one that is still more so */
function climb(h: Highest, dots: Dot[], sign: number): Way {
  let best = dots.reduce((a, b) => (sign * b.peak > sign * a.peak ? b : a));
  for (let step = 0.06; step > 0.002;) {
    let next = best;
    for (const q of [[1, 0, 0], [0, 1, 0], [0, 0, 1], [-1, 0, 0], [0, -1, 0], [0, 0, -1]]) {
      const dir = unit(best.dir.map((c, i) => c + step * q[i])), peak = highest(h, dir).value;
      if (sign * peak > sign * next.peak) next = { dir, peak };
    }
    if (next === best) step /= 2; else best = next;
  }
  return best.dir;
}
export const unit = (v: number[]): Way => { const l = Math.hypot(...v) || 1; return [v[0] / l, v[1] / l, v[2] / l]; };

/** An empty scene for `paint` */
export function liveScene(d: LiveData): PartScene {
  const none = () => ({ point: 0, value: 0 });
  return { shape: 'solid', thickness: null, points: d.points, tris: d.tris, edges: new Uint32Array(), kinds: ['vonmises', 'deform'], max: { vonmises: 1, deform: 1 }, exaggeration: 1,
    frames: [{ i: 0, u: new Float32Array(3 * d.n), values: { vonmises: new Float32Array(d.n), deform: new Float32Array(d.n) } }], peak: { vonmises: none(), deform: none() } };
}
/** Writes stress, movement and the largest movement of `force` newtons along `dir` into the scene; `soft`: E solved with / E now */
export function paint(d: LiveData, scene: PartScene, dir: Way, force: number, soft: number): void {
  const { n, s, u } = d, k = force / d.N, [frame] = scene.frames, { vonmises, deform } = frame.values, c = [0, 0, 0, 0, 0, 0];
  const w = shares(d.pin, dir).map((v) => v * k);
  let top = 0, far = 0;
  for (let i = 0; i < n; i++) {
    for (let q = 0; q < 6; q++) { let v = 0; for (let j = 0; j < w.length; j++) v += w[j] * s[(6 * j + q) * n + i]; c[q] = v; }
    vonmises[i] = Math.sqrt(0.5 * ((c[0] - c[1]) ** 2 + (c[1] - c[2]) ** 2 + (c[2] - c[0]) ** 2) + 3 * (c[3] ** 2 + c[4] ** 2 + c[5] ** 2));
    let a = 0, b = 0, e = 0;
    for (let j = 0; j < w.length; j++) { const at = 3 * (j * n + i), v = soft * w[j]; a += v * u[at]; b += v * u[at + 1]; e += v * u[at + 2]; }
    frame.u[3 * i] = a; frame.u[3 * i + 1] = e; frame.u[3 * i + 2] = -b;
    deform[i] = Math.hypot(a, b, e);
    if (deform[i] > top) { top = deform[i]; far = i; }
  }
  scene.max.deform = top || 1;
  scene.peak.deform = { point: far, value: top };
}

/** A round number not below `v`: 1, 2, 5, 10, … */
export function nice(v: number): number {
  const p = 10 ** Math.floor(Math.log10(v)), q = v / p;
  return p * (q <= 1.0001 ? 1 : q <= 2.0001 ? 2 : q <= 5.0001 ? 5 : 10);
}
