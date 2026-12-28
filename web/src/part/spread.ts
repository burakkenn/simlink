/** 1000 parts that are all a little different: every one has a load it starts to yield at, the rest is counting. */
export const PARTS = 1000, MORE = 200_000;

/** one size of the part: smaller, as drawn, larger (mm), and the highest stress ANSYS found at each */
export interface SizeEffect { at: number[]; s: number[] }

/** Normal random numbers, the same ones for the same seed; none further out than 4. */
export function normals(n: number, seed: number): Float32Array {
  const out = new Float32Array(n);
  let a = Math.imul(seed, 0x9e3779b1) | 0;
  const r = () => { a = (a + 0x6d2b79f5) | 0; let q = Math.imul(a ^ (a >>> 15), 1 | a); q = (q + Math.imul(q ^ (q >>> 7), 61 | q)) ^ q; return ((q ^ (q >>> 14)) >>> 0) / 4294967296; };
  for (let i = 0; i < n; i++) out[i] = Math.max(-4, Math.min(4, Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(2 * Math.PI * r())));
  return out;
}

/** The stress at this size as a share of the one as drawn: through the three solves, straight in logarithms between them. */
export function effect(q: SizeEffect, size: number): number {
  const x = Math.log(Math.max(size, 0.2 * q.at[1]) / q.at[1]), k = x < 0 ? 0 : 2;
  return Math.exp((x * Math.log(q.s[k] / q.s[1])) / Math.log(q.at[k] / q.at[1]));
}
/** ± mm up to which no part lies outside of what was solved: the random numbers end at 4, which is twice the ± */
export const reach = (sizes: SizeEffect[]): number => Math.min(...sizes.map((q) => Math.min(q.at[1] - q.at[0], q.at[2] - q.at[1]) / 2));
/** ± % in which the stress of 95 of 100 parts stays when the size does so in ± `mm`; also when both sides raise it */
export function moves(q: SizeEffect, mm: number): number {
  let n = 0, a = 0, b = 0;
  for (let z = -4; z <= 4; z += 0.05) { const w = Math.exp((-z * z) / 2), v = Math.log(effect(q, q.at[1] + (z * mm) / 2)); n += w; a += w * v; b += w * v * v; }
  return 200 * Math.sqrt(Math.max(0, b / n - (a / n) ** 2));
}

/** ± in which 95 of 100 parts stay: yield % and load % of the mean, every size in mm */
export interface Spread { dy: number; df: number; dt: number }
/** random numbers of `n` parts: strength, load and one row for every size */
export interface Draw { y: Float32Array; f: Float32Array; t: Float32Array[] }
export const draw = (n: number, seed: number, sizes: number): Draw => ({ y: normals(n, seed * 10 + 1), f: normals(n, seed * 10 + 2), t: Array.from({ length: sizes }, (_, k) => normals(n, seed * 10 + 3 + k)) });

export const strength = (d: Draw, i: number, w: Spread): number => Math.max(0.01, 1 + (d.y[i] * w.dy) / 200);
export const loadShare = (d: Draw, i: number, w: Spread): number => Math.max(0.01, 1 + (d.f[i] * w.df) / 200);
export const sizeAt = (d: Draw, i: number, k: number, q: SizeEffect, w: Spread): number => q.at[1] + (d.t[k][i] * w.dt) / 2;
/** stress of every part from its sizes alone, as a share of the part as drawn */
export function shapes(d: Draw, sizes: SizeEffect[], w: Spread): Float32Array {
  const out = new Float32Array(d.y.length).fill(1);
  if (w.dt > 0) sizes.forEach((q, k) => { for (let i = 0; i < out.length; i++) out[i] *= effect(q, sizeAt(d, i, k, q, w)); });
  return out;
}
/** The load every part starts to yield at, as a share of the load at which the part as drawn does. */
export const limits = (d: Draw, shape: Float32Array, w: Spread): Float32Array => Float32Array.from(shape, (s, i) => strength(d, i, w) / (loadShare(d, i, w) * s));

/** how many of the sorted ones lie below */
export function below(sorted: Float32Array, v: number): number {
  let a = 0, b = sorted.length;
  while (a < b) { const m = (a + b) >> 1; if (sorted[m] < v) a = m + 1; else b = m; }
  return a;
}
/** the share of strength, load and sizes in how far apart the parts are; all 0 when they are the same */
export function shares(w: Spread, sizes: SizeEffect[]): number[] {
  const v = [w.dy ** 2, w.df ** 2, sizes.reduce((a, q) => a + moves(q, w.dt) ** 2, 0)], all = v[0] + v[1] + v[2] || 1;
  return v.map((q) => q / all);
}
/** the next number someone would put at the end of a scale */
export function round(v: number): number {
  const e = 10 ** Math.floor(Math.log10(v) + 1e-9);
  return Number(([1, 1.5, 2, 3, 4, 5, 6, 8, 10].find((k) => k * e >= v * 0.9999)! * e).toPrecision(3));
}
/** never more than it was: three digits */
export function floor3(v: number): number {
  if (!(v > 0)) return 0;
  const e = 10 ** (Math.floor(Math.log10(v)) - 2);
  return Number((Math.floor(v / e + 1e-6) * e).toPrecision(3));
}

/** Fewer triangles for something drawn a thousand times: corners that lie in the same cell become one. */
export function coarser(position: ArrayLike<number>, index: ArrayLike<number>, most: number): { position: Float32Array; index: Uint32Array } {
  let p = Float32Array.from(position), t = Uint32Array.from(index);
  const low = [Infinity, Infinity, Infinity], high = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < p.length; i++) { low[i % 3] = Math.min(low[i % 3], p[i]); high[i % 3] = Math.max(high[i % 3], p[i]); }
  const span = high.map((v, k) => v - low[k] || 1), size = Math.max(...span);
  for (let cells = 64; t.length > 3 * most && cells >= 4; cells = Math.floor(cells * 0.75)) {
    const along = span.map((v) => Math.max(4, (cells * v) / size)); // a thin part keeps its thickness
    const of = new Map<number, number>(), to = new Uint32Array(position.length / 3), points: number[] = [];
    for (let i = 0; i < to.length; i++) {
      const [x, y, z] = [0, 1, 2].map((k) => Math.floor(((position[3 * i + k] - low[k]) / span[k]) * along[k] * 0.9999)), cell = x + 128 * (y + 128 * z);
      if (!of.has(cell)) { of.set(cell, points.length / 3); points.push(position[3 * i], position[3 * i + 1], position[3 * i + 2]); }
      to[i] = of.get(cell)!;
    }
    const left: number[] = [];
    for (let i = 0; i < index.length; i += 3) { const [a, b, c] = [to[index[i]], to[index[i + 1]], to[index[i + 2]]]; if (a !== b && b !== c && a !== c) left.push(a, b, c); }
    if (!left.length) break;
    p = Float32Array.from(points); t = Uint32Array.from(left);
  }
  return { position: p, index: t };
}
