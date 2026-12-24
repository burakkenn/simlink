import { describe, expect, it } from 'vitest';
import { Vector3 } from 'three';
import { between, Broken, crackLine, principal, Surface, tensor, weakPlaces } from './crack';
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

describe('principal stresses', () => {
  it('of a pull, of shear and of a mixed state', () => {
    expect(principal([5, 0, 0, 0, 0, 0]).map((q) => q.value)).toEqual([5, 0, 0]);
    const shear = principal([0, 0, 0, 3, 0, 0]);
    expect(shear.map((q) => Number(q.value.toFixed(9)) + 0)).toEqual([3, 0, -3]);
    expect(Math.abs(dot(shear[0].way, unit([1, 1, 0])))).toBeCloseTo(1, 9);
    const c = [40, -10, 25, 12, -7, 30], all = principal(c);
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
    const left = new Broken(d, new Vector3(-30, 0, 0), 141).find(round), right = new Broken(d, new Vector3(30, 0, 0), 141).find(round);
    expect(left.suspects[0].match).toBeGreaterThan(0.97);
    expect(left.suspects[0].dir[0]).toBeGreaterThan(0.9);
    expect(right.suspects[0].dir[2]).toBeLessThan(-0.9); // up would press it together
    expect(right.dots).toHaveLength(round.length / 2);
    expect(right.dots.every((q) => q.peak <= 1)).toBe(true);
    expect([left.edge, right.edge]).toEqual([false, false]);
  });
  it('a direction and its opposite fit alike', () => {
    const b = new Broken(d, new Vector3(30, 0, 0), 141), dir = unit([0.3, 0.2, -0.8]);
    expect(b.match(dir)).toBeCloseTo(b.match(dir.map((c) => -c) as Way), 12);
    expect(dot(b.opening(dir), b.opening(dir.map((c) => -c) as Way))).toBeCloseTo(1, 12);
  });
  it('says so when no load explains the place, and beside a held face', () => {
    const weak = { ...d, s: d.s.map((v) => v * 0.3) }, at = new Vector3(30, 0, 0), found = new Broken(weak, at, 141).find(round);
    expect(found.suspects[0].match).toBeCloseTo(0.3, 1);
    expect(sayCrack(found, true)).toMatchObject({ tone: 'bad', warn: [] });
    const high = { ...d, s: d.s.map((v) => v * 1.5), edge: d.watch }, near = new Broken(high, at, 141).find(round);
    expect(near.edge).toBe(true);
    expect(near.suspects.every((q) => q.match <= 1)).toBe(true);
    expect(sayCrack(near, true).tone).toBe('amber');
    expect(sayCrack(near, false).warn).toHaveLength(2);
  });
  it('finds a direction that lies between those that were tried', () => {
    const at = { at: new Uint32Array([10 * N + 4, 10 * N + 16]), m: new Float32Array([1e6, 1e6, 100, 0, 0, 0, ...m(0, 0)]) };
    const s1 = new Float32Array(18 * n);
    for (let i = 0; i < n; i++) if (points[3 * i] > 0) s1[14 * n + i] = 10; // zz under Z, only on the right
    const slim: LiveData = { ...d, s: s1, watch: at }, [best] = new Broken(slim, new Vector3(30, 0, 0), 141).find(round).suspects;
    expect(best.match).toBeGreaterThan(0.95);
    expect(best.dir[2]).toBeGreaterThan(0.999); // a pull, not a push
  });
  it('reads a value between three points', () => {
    const at = new Surface(points, d.tris).at(new Vector3(-31.5, 4, 2));
    expect(between(points, at).distanceTo(new Vector3(-31.5, 0, 2))).toBeLessThan(1e-5);
  });
  it('knows where this part can break', () => {
    const places = weakPlaces(d, round, 141);
    expect(places.map((p) => p.x).sort((a, b) => a - b)).toEqual([-30, 30]);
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
  });
  it('names directions and shares', () => {
    expect([[0, 0, -1], [1, 0.1, 0], [0, -0.7, -0.6]].map((v) => wayName(unit(v)))).toEqual(['aşağı', '+X', '−Y ile aşağı arası']);
    expect([0.999, 0.994, 0.231].map(percent)).toEqual(['%100', '%99', '%23']);
  });
});
