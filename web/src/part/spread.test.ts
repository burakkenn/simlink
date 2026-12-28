import { describe, expect, it } from 'vitest';
import { below, coarser, draw, effect, floor3, limits, moves, normals, reach, round, shapes, shares, type SizeEffect } from './spread';

/** a wall of 8 mm in bending: stress goes with 1 / t² */
const wall: SizeEffect = { at: [7.2, 8, 8.8], s: [7.2, 8, 8.8].map((t) => 100 * (8 / t) ** 2) };
const none = { dy: 0, df: 0, dt: 0 };
/** share of the normal distribution below -b */
const tail = (b: number) => { let s = 0; for (let x = -b; x > -9; x -= 1e-3) s += Math.exp((-x * x) / 2) * 1e-3; return s / Math.sqrt(2 * Math.PI); };

describe('the random numbers', () => {
  it('are normal and the same for the same seed', () => {
    const z = normals(200_000, 3), mean = z.reduce((a, v) => a + v, 0) / z.length;
    expect(mean).toBeCloseTo(0, 2);
    expect(Math.sqrt(z.reduce((a, v) => a + (v - mean) ** 2, 0) / z.length)).toBeCloseTo(1, 2);
    expect(z.filter((v) => Math.abs(v) < 1.96).length / z.length).toBeCloseTo(0.95, 2);
    expect(normals(5, 7)).toEqual(normals(5, 7));
    expect(normals(5, 7)).not.toEqual(normals(5, 8));
  });
  it('do not go together: strength, load and every size', () => {
    const d = draw(200_000, 1, 2), rows = [d.y, d.f, ...d.t];
    rows.forEach((a, i) => rows.slice(0, i).forEach((b) => expect(Math.abs(a.reduce((s, v, k) => s + v * b[k], 0) / a.length)).toBeLessThan(0.01)));
  });
});

describe('what a size does', () => {
  it('goes through the three solves and follows a power between and beyond them', () => {
    wall.at.forEach((t, k) => expect(effect(wall, t)).toBeCloseTo(wall.s[k] / 100, 9));
    for (const t of [6, 7.7, 8.3, 9.5]) expect(effect(wall, t)).toBeCloseTo((8 / t) ** 2, 9);
    expect(moves(wall, 0.08)).toBeCloseTo(2, 1); // 1 % of the size, 2 % of the stress
  });
  it('no part is outside of what was solved', () => {
    const far = { at: [2.9, 3, 3.6], s: [101, 100, 90] }, w = { ...none, dt: reach([wall, far]) }, d = draw(100_000, 1, 2);
    expect(w.dt).toBeCloseTo(0.05, 9);
    for (let i = 0; i < 100_000; i++) { const v = 3 + (d.t[1][i] * w.dt) / 2; expect(v >= 2.9 - 1e-6 && v <= 3.6).toBe(true); }
  });
  it('is seen when both sides raise the stress', () => {
    const v = { at: [9, 10, 11], s: [120, 100, 120] };
    expect(moves(v, 0.5)).toBeGreaterThan(2);
    expect(shares({ ...none, dt: 0.5 }, [v])[2]).toBe(1);
  });
  it('keeps the two sides apart, and nothing explodes far away', () => {
    const kink = { at: [9, 10, 11], s: [130, 100, 100] };
    expect(effect(kink, 10.7)).toBe(1);
    expect(effect(kink, 9.5)).toBeGreaterThan(1.1);
    expect(Number.isFinite(effect(kink, -5))).toBe(true);
  });
});

describe('counting', () => {
  const N = 200_000;
  it('agrees with the theory of strength against load', () => {
    const w = { dy: 12, df: 20, dt: 0 }, d = draw(N, 5, 0), all = limits(d, shapes(d, [], w), w).sort();
    for (const q of [0.7, 0.8, 0.9, 1]) { // y < q f, both normal
      const b = (1 - q) / Math.hypot(0.06, 0.1 * q), want = tail(b);
      expect(Math.abs(below(all, q) / N - want)).toBeLessThan(0.0002 + 4 * Math.sqrt(want / N));
    }
  });
  it('counts a size like a strength that spreads twice as wide', () => {
    const w = { ...none, dt: 0.32 }, d = draw(N, 5, 1), all = limits(d, shapes(d, [wall], w), w).sort(); // yields when (t / 8)² < q
    for (const q of [0.95, 0.97, 1]) expect(Math.abs(below(all, q) / N - tail((1 - Math.sqrt(q)) / 0.02))).toBeLessThan(0.004);
  });
  it('without differences all of them are the part as drawn', () => {
    const d = draw(1000, 2, 1);
    expect(new Set(limits(d, shapes(d, [wall], none), none))).toEqual(new Set([1]));
    expect(shares(none, [wall])).toEqual([0, 0, 0]);
  });
  it('gives each its part of the differences', () => {
    const s = shares({ dy: 3, df: 4, dt: 0 }, [wall]);
    expect(s).toEqual([9 / 25, 16 / 25, 0]);
    expect(shares({ dy: 0, df: 0, dt: 0.1 }, [wall])[2]).toBe(1);
  });
  it('finds a place among the sorted ones', () => {
    const v = Float32Array.from([1, 2, 2, 5]);
    expect([0, 1, 2, 3, 9].map((q) => below(v, q))).toEqual([0, 0, 1, 3, 4]);
  });
});

it('numbers someone would write, never above the limit', () => {
  expect([3340 * 1.5, 0.37, 100, 1201].map(round)).toEqual([6000, 0.4, 100, 1500]);
  expect([2348.9, 99.96, 0.12345, 2340, 0, NaN].map(floor3)).toEqual([2340, 99.9, 0.123, 2340, 0, 0]);
});

it('a fine part gets fewer triangles and keeps its shape', () => {
  const n = 150, p: number[] = [], t: number[] = [];
  for (let i = 0; i <= n; i++) for (let j = 0; j <= n; j++) { p.push(i, 10 * Math.sin(i / 20), j); if (i < n && j < n) { const a = i * (n + 1) + j; t.push(a, a + 1, a + n + 1, a + 1, a + n + 2, a + n + 1); } }
  const c = coarser(p, t, 4000), x = c.position.filter((_, i) => i % 3 === 0);
  expect(c.index.length / 3).toBeLessThanOrEqual(4000);
  expect(c.index.length / 3).toBeGreaterThan(1000);
  expect(Math.max(...c.index)).toBeLessThan(c.position.length / 3);
  expect(Math.max(...x) - Math.min(...x)).toBeGreaterThan(0.95 * n);
  expect(coarser(p.slice(0, 9), [0, 1, 2], 4000).index.length).toBe(3);
});

describe('a long thin part drawn a thousand times', () => {
  it('keeps its thickness and is never empty', () => {
    const p: number[] = [], t: number[] = [], n = 300; // a 300 × 1 × 1 bar, four corners at each step
    for (let i = 0; i <= n; i++) p.push(i, 0, 0, i, 1, 0, i, 1, 1, i, 0, 1);
    for (let i = 0; i < n; i++) for (let k = 0; k < 4; k++) { const a = 4 * i + k, b = 4 * i + ((k + 1) % 4); t.push(a, b, a + 4, b, b + 4, a + 4); }
    const got = coarser(p, t, 400);
    expect(got.index.length).toBeGreaterThan(0);
    expect(got.index.length).toBeLessThanOrEqual(1200);
    for (const k of [1, 2]) expect(new Set([...got.position].filter((_, i) => i % 3 === k)).size).toBe(2);
  });
});
