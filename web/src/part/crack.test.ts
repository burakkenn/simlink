import { describe, expect, it } from 'vitest';
import { Vector3 } from 'three';
import { between, Broken, crackLine, principal, pull, Pulls, Surface, tensor, weakPlaces } from './crack';
import { percent, sayCrack, wayName } from './crackWords';
import { lookRound, unit, type LiveData, type Way } from './live';

/** A plate of 100 × 100 on the stage's ground (y up), in a grid of points. X pulls its left half along X, Z of the file bends its right half. */
const N = 21, n = N * N, points = new Float32Array(3 * n), s = new Float32Array(18 * n), index: number[] = [];
for (let i = 0; i < n; i++) {
  const x = 5 * (i % N) - 50, z = 5 * Math.floor(i / N) - 50;
  points.set([x, 0, z], 3 * i);
  s[i] = x < 0 ? 100 : 20; // xx under X
  s[12 * n + 1 * n + i] = x < 0 ? -30 : -200; // yy under Z: down pulls
  if (i % N < N - 1 && i < n - N) index.push(i, i + N, i + 1, i + 1, i + N, i + N + 1);
}
const m = (x: number, z: number) => [x * x, 0, z * z, 0, 0, -0.5 * x * z * 0]; // squares of the two halves, apart
const d: LiveData = { n, N: 1000, E: 70000, points, tris: new Uint32Array(index), s, u: new Float32Array(9 * n), edge: null,
  watch: { at: new Uint32Array([10 * N + 4, 10 * N + 16]), m: new Float32Array([...m(100, 30), ...m(20, 200)]) }, move: { at: new Uint32Array([0]), m: new Float32Array(6) } };
const round = lookRound(d.watch), dot = (a: Way, b: Way) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

const broken = (of: LiveData, at: Vector3, thickness?: number) => new Broken(of, new Surface(of.points, of.tris).at(at), 141, thickness);

describe('principal stresses', () => {
  it('of a pull, of shear and of a mixed state', () => {
    expect(principal([5, 0, 0, 0, 0, 0]).map((q) => q.value)).toEqual([5, 0, 0]);
    const shear = principal([0, 0, 0, 3, 0, 0]);
    expect(shear.map((q) => Number(q.value.toFixed(9)) + 0)).toEqual([3, 0, -3]);
    expect(Math.abs(dot(shear[0].way, unit([1, 1, 0])))).toBeCloseTo(1, 9);
    const c = [40, -10, 25, 12, -7, 30], all = principal(c);
    for (const q of [c, [5, 0, 0, 0, 0, 0], [0, 0, 0, 3, 0, 0], [-4, -4, -4, 0, 0, 0], [-9, -2, -5, 1, 0, 2]] as [number, number, number, number, number, number][]) expect(pull(...q)).toBeCloseTo(principal(q)[0].value, 9);
    expect(all.reduce((a, q) => a + q.value, 0)).toBeCloseTo(55, 9);
    for (const { value, way: [x, y, z] } of all) {
      expect(c[0] * x + c[3] * y + c[5] * z).toBeCloseTo(value * x, 8);
      expect(c[3] * x + c[1] * y + c[4] * z).toBeCloseTo(value * y, 8);
      expect(c[5] * x + c[4] * y + c[2] * z).toBeCloseTo(value * z, 8);
    }
  });
});

describe('Kırık dedektifi', () => {
  it('finds the direction that makes the place the weakest, the way round that pulls it open', () => {
    const left = broken(d, new Vector3(-30, 0, 0)).find(round), right = broken(d, new Vector3(30, 0, 0)).find(round);
    expect(left.suspects[0].match).toBeGreaterThan(0.97);
    expect(left.suspects[0].dir[0]).toBeGreaterThan(0.4); // every pull along X that does not pull down as well: the middle of them
    expect(left.suspects.every((q) => q.dir[0] > 0)).toBe(true);
    expect(right.suspects[0].dir[2]).toBeLessThan(-0.9); // up would press it together
    expect(right.dots).toHaveLength(round.length / 2);
    expect(right.dots.every((q) => q.peak <= 1)).toBe(true);
    expect([left.edge, right.edge]).toEqual([false, false]);
  });
  it('a load that presses the place together does not explain it', () => {
    const b = broken(d, new Vector3(30, 0, 0)), dir = unit([0.3, 0.2, -0.8]);
    expect(b.match(dir)).toBeGreaterThan(0.97);
    expect(b.match(dir.map((c) => -c) as Way)).toBeLessThan(0.3);
    expect(dot(b.opening(dir), b.opening(dir.map((c) => -c) as Way))).toBeCloseTo(1, 12);
  });
  it('opens the way that pulls the hardest, not the way that strains the hardest', () => {
    const s1 = new Float32Array(18 * n); // two neighbours: one 120 pressed under X, one 130 and 65 pulled, whose von Mises is lower
    for (let i = 0; i < n; i++) if (points[3 * i] > 0) { const odd = i % 2 === 1; s1[i] = odd ? -120 : 130; s1[n + i] = odd ? 0 : 65; }
    expect(broken({ ...d, s: s1 }, new Vector3(30, 0, 0)).opening([1, 0, 0])).toEqual([1, 0, 0]);
  });
  it('pressed means hardly pulled there, and pulled by the opposite load', () => {
    const b = broken(d, new Vector3(30, 0, 0));
    expect([b.presses([0, 0, 1]), b.presses([0, 0, -1])]).toEqual([true, false]);
    // shear with a little pressure: 95 pulled one way round, 105 the other. Neither is pressed
    const s1 = new Float32Array(18 * n);
    for (let i = 0; i < n; i++) { s1[i] = -10; s1[3 * n + i] = 100; }
    const shear = broken({ ...d, s: s1 }, new Vector3(30, 0, 0));
    expect(shear.opening([1, 0, 0])[0]).toBe(-1);
    expect([shear.presses([1, 0, 0]), shear.presses([-1, 0, 0])]).toEqual([false, false]);
    // both ways round fit: both have their dots
    const { dots } = shear.find(round), fit = (sign: number) => dots.filter((q) => q.peak >= 0.6 && sign * q.dir[0] > 0.9).length;
    expect(fit(1)).toBeGreaterThan(5);
    expect(fit(-1)).toBe(fit(1));
  });
  it('a tap on a thin wall stays on its side, also where a point of the other side is nearer', () => {
    // 100 x 100 x 2: the top is pulled under X, the bottom pressed; the points of the bottom lie under the middle of the triangles of the top
    const p: number[] = [], tri: number[] = [], G = 9, C = G * G, sx = new Float32Array(18 * 2 * C);
    for (const [y, shift] of [[1, 0], [-1, 6.25 * 0.6667]]) for (let i = 0; i < C; i++) p.push(12.5 * (i % G) - 50 + shift, y, 12.5 * Math.floor(i / G) - 50 + shift);
    for (let i = 0; i < 2 * C; i++) {
      sx[i] = i < C ? 100 : -100;
      const k = i % C, o = i < C;
      if (k % G < G - 1 && k < C - G) for (const [a, b, c] of [[i, i + G, i + 1], [i + 1, i + G, i + G + 1]]) tri.push(a, ...(o ? [b, c] : [c, b]));
    }
    const thin: LiveData = { ...d, n: 2 * C, points: new Float32Array(p), tris: new Uint32Array(tri), s: sx, u: new Float32Array(18 * C).fill(1) };
    const at = new Vector3(4.1667, 1, 4.1667), b = broken(thin, at, 2), near = new Vector3().fromArray(p, 3 * (C + 40));
    expect(near.distanceTo(at)).toBeLessThan(Math.min(...[40, 41, 49].map((i) => new Vector3().fromArray(p, 3 * i).distanceTo(at))));
    expect(b.near.every((i) => i < C)).toBe(true);
    expect([b.presses([1, 0, 0]), b.presses([-1, 0, 0])]).toEqual([false, true]);
  });
  it('a direction that fits comes before one that does not, however little load that one needs', () => {
    // the place: 100 under X, 57 under Y; elsewhere 105 under X and 100 under Y. In twelfths the shares are alike only when rounded
    for (const [x, y] of [[0.62, 0.56], [0.95, 0.885]]) {
      const s1 = new Float32Array(18 * n);
      for (let i = 0; i < n; i++) { const here = points[3 * i] > 0; s1[i] = here ? 100 * x : 100; s1[7 * n + i] = here ? 1000 * y : 1000; }
      const [best] = broken({ ...d, s: s1, watch: { ...d.watch, m: new Float32Array(12) } }, new Vector3(30, 0, 0)).find([], [[1, 0, 0], [0, 1, 0]]).suspects;
      expect(best.match).toBeCloseTo(x, 5);
    }
  });
  it('says so when no load explains the place, and beside a held face', () => {
    const right = (by: number, from = 0) => d.s.map((v, i) => (points[3 * (i % n)] >= from ? v * by : v)), at = new Vector3(30, 0, 0);
    const weak = { ...d, s: right(0.06) }, found = broken(weak, at).find(round);
    expect(found.suspects[0].match).toBeCloseTo(0.4, 1); // 12 of 30
    expect(sayCrack(found, true)).toMatchObject({ tone: 'bad', warn: [] });
    const u = d.u.map((_, i) => (points[3 * (Math.floor(i / 3) % n)] >= 45 ? 0 : 1)); // held from there on
    const high = { ...d, s: right(1.5, 40), u, edge: d.watch }, near = broken(high, new Vector3(45, 0, 0)).find(round);
    expect(points[3 * new Pulls(high, 141).highest([0, 0, -1]).point]).toBeLessThan(40);
    expect(near.edge).toBe(true);
    expect(near.suspects.every((q) => q.match <= 1)).toBe(true);
    expect(sayCrack(near, true).tone).toBe('amber');
    expect(sayCrack(near, false).warn).toHaveLength(2);
  });
  it('finds a direction that lies between those that were tried', () => {
    const s1 = new Float32Array(18 * n);
    for (let i = 0; i < n; i++) { // zz under Z on the right; X and Y pull far harder on the left, whichever way round
      const x = points[3 * i], way = points[3 * i + 2] < 0 ? 1000 : -1000;
      if (x > 0) s1[14 * n + i] = 10; else s1[(x < -25 ? 0 : 6) * n + i] = way;
    }
    const slim: LiveData = { ...d, s: s1, watch: { ...d.watch, m: new Float32Array(12) } }, [best] = broken(slim, new Vector3(30, 0, 0)).find(round).suspects;
    expect(best.match).toBeGreaterThan(0.95);
    expect(best.dir[2]).toBeGreaterThan(0.999); // a pull, not a push
  });
  it('reads a value between three points', () => {
    const at = new Surface(points, d.tris).at(new Vector3(-31.5, 4, 2));
    expect(between(points, at).distanceTo(new Vector3(-31.5, 0, 2))).toBeLessThan(1e-5);
  });
  it('knows where this part can break', () => {
    const places = weakPlaces(d, round, 141);
    expect(places.map((p) => p.x < 0).sort()).toEqual([false, true]);
    expect(new Surface(points, d.tris).at(places[0]).p.distanceTo(places[0])).toBeLessThan(1e-6);
  });
  it('draws the crack square to the pull and stays on the part', () => {
    const surface = new Surface(points, d.tris), { line, middle } = crackLine(d, surface, surface.at(new Vector3(-30, 0, 2)), [1, 0, 0], 141, () => new Vector3());
    expect(line.length).toBeGreaterThan(20);
    expect(line[middle].z).toBeCloseTo(2, 6);
    expect(Math.max(...line.map((p) => Math.abs(p.x + 30)))).toBeLessThan(1e-6); // pulled along X: it runs across
    const end = crackLine(d, surface, surface.at(new Vector3(-30, 0, 47)), [1, 0, 0], 141, () => new Vector3()).line;
    expect(Math.max(...end.map((p) => p.z))).toBeLessThanOrEqual(50);
    expect(tensor(d, 0, [1, 0, 0])[0]).toBe(100);
    // where nothing is pulled there is no line to draw
    expect(crackLine(d, surface, surface.at(new Vector3(-30, 0, 2)), [-1, 0, 0], 141, () => new Vector3()).line).toHaveLength(1);
  });
  it('names directions and shares', () => {
    expect([[0, 0, -1], [1, 0.1, 0], [0, -0.7, -0.6]].map((v) => wayName(unit(v)))).toEqual(['aşağı', '+X', '−Y ile aşağı arası']);
    expect([0.999, 0.994, 0.231].map(percent)).toEqual(['%100', '%99', '%23']);
  });
});
