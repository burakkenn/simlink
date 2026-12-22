import { describe, expect, it } from 'vitest';
import { bodyLength, flatShape, plateShape, profile } from './shapes';

const NOTCHED = { D: 12.7, d: 6.35, r: 3.18, Le: 25.4, Lc: 76.2, R: 6.35, Dg: 25.4, pull: 1 };
const TENSILE = { D: 12.5, L0: 50, Lc: 60, R: 10, Dg: 20, defect: 0.001 };
const FLAT = { W: 12.5, t: 3, L0: 50, Lc: 57, R: 12.5, Wg: 20, defect: 0.001 };

const at = (p: { y: number[]; r: number[] }, y: number) => {
  const i = p.y.findIndex((v) => v >= y);
  if (i <= 0) return p.r[Math.max(i, 0)];
  const f = (y - p.y[i - 1]) / (p.y[i] - p.y[i - 1]);
  return p.r[i - 1] + f * (p.r[i] - p.r[i - 1]);
};
const rising = (y: number[]) => y.every((v, i) => i === 0 || v > y[i - 1]);

describe('profile', () => {
  it('notched: notch root at the middle, full diameter outside the notch', () => {
    const p = profile('notched', NOTCHED);
    expect(at(p, 0)).toBeCloseTo(6.35 / 2, 6);
    for (const y of [3.3, -3.3, 20, -20, 38]) expect(at(p, y)).toBeCloseTo(12.7 / 2, 6);
    expect(rising(p.y)).toBe(true);
  });

  it('notched: the bottom is a circle of radius r', () => {
    const p = profile('notched', NOTCHED);
    p.y.forEach((y, i) => {
      if (Math.abs(y) < 3.1) expect(Math.hypot(y, NOTCHED.d / 2 + NOTCHED.r - p.r[i])).toBeCloseTo(NOTCHED.r, 6);
    });
  });

  it('notched: r smaller than the depth gives a U with straight flanks', () => {
    const p = profile('notched', { ...NOTCHED, r: 1 });
    expect(at(p, 0)).toBeCloseTo(3.175, 6);
    expect(at(p, 0.9999)).toBeLessThan(3.175 + 1.001); // still at the bottom arc just inside the flank
    expect(at(p, 1.001)).toBeCloseTo(6.35, 6); // and out at the surface just past it
    expect(rising(p.y)).toBe(true);
  });

  it('notched: r larger than the depth stops where the arc meets the surface', () => {
    const p = profile('notched', { ...NOTCHED, r: 6 });
    const w = Math.sqrt(6 ** 2 - (6 - 3.175) ** 2); // half_width in notched.py
    expect(at(p, w)).toBeCloseTo(6.35, 5);
    expect(at(p, w - 0.3)).toBeLessThan(6.3);
  });

  it('tensile: reaches the grip, has the length ANSYS models, and the small middle defect', () => {
    const p = profile('tensile', TENSILE);
    expect(Math.max(...p.r)).toBeCloseTo(10, 9);
    expect(p.y.at(-1)).toBeCloseTo(30 + 10 + 20, 9); // Lc/2 + max(R, rise) + Dg
    expect(p.y[0]).toBeCloseTo(-60, 9);
    expect(at(p, 0)).toBeCloseTo(6.25 * 0.999, 9);
    expect(at(p, 30)).toBeCloseTo(6.25, 6);
    expect(at(p, 30 + 5)).toBeCloseTo(6.25 + 10 - Math.sqrt(75), 1); // on the fillet arc
    expect(bodyLength('tensile', TENSILE)).toBeCloseTo(120, 9);
  });

  it('stays usable for sizes the solver would refuse', () => {
    for (const p of [profile('notched', { ...NOTCHED, d: 13 }), profile('tensile', { ...TENSILE, Dg: 8 }),
      profile('tensile', { ...TENSILE, R: 1 }), profile('notched', { ...NOTCHED, r: 20, Lc: 10 })]) {
      expect(rising(p.y)).toBe(true);
      expect(p.r.every((r) => r > 0 && Number.isFinite(r))).toBe(true);
    }
  });

  it('stays usable while a size box passes through 0 or below', () => {
    const finite = (v: number[]) => v.every(Number.isFinite);
    const PLATE = { W: 50, L: 200, t: 5, d: 10 };
    for (const [key, base] of [['plate', PLATE], ['tensile', TENSILE], ['flat', FLAT], ['notched', NOTCHED]] as const) {
      for (const name of Object.keys(base)) for (const value of [0, -1, 1e-9]) {
        const p: Record<string, number> = { ...base, [name]: value }, at = `${key} ${name}=${value}`;
        expect(Number.isFinite(bodyLength(key, p)), at).toBe(true);
        if (key === 'tensile' || key === 'notched') {
          const { y, r } = profile(key, p);
          expect(finite([...y, ...r]), at).toBe(true);
        } else {
          const s = key === 'plate' ? plateShape(p) : flatShape(p);
          expect(finite([s.outline, ...s.holes].flat(2)), at).toBe(true);
        }
      }
    }
  });

  it('notched: r = 0 is a sharp slot down to the root', () => {
    const p = profile('notched', { ...NOTCHED, r: 0 });
    expect(at(p, 0)).toBeCloseTo(6.35 / 2, 2);
    expect(at(p, 0.01)).toBeCloseTo(6.35, 6);
  });
});

const area = (ring: [number, number][]) =>
  ring.reduce((s, [x, y], i) => { const [u, v] = ring[(i + 1) % ring.length]; return s + (x * v - u * y) / 2; }, 0);

describe('flat shapes stand upright', () => {
  it('plate: length along y, a round hole in the middle', () => {
    const s = plateShape({ W: 50, L: 200, t: 5, d: 10 });
    expect(s.thickness).toBe(5);
    expect(Math.max(...s.outline.map((p) => p[1]))).toBe(100);
    expect(Math.max(...s.outline.map((p) => p[0]))).toBe(25);
    expect(s.holes).toHaveLength(1);
    for (const [x, y] of s.holes[0]) expect(Math.hypot(x, y)).toBeCloseTo(5, 9);
    expect(area(s.outline)).toBeGreaterThan(0); // material on the left of both rings
    expect(area(s.holes[0])).toBeLessThan(0);
  });

  it('flat: the round profile with widths, and the thickness', () => {
    const s = flatShape(FLAT);
    expect(s.thickness).toBe(3);
    expect(s.holes).toHaveLength(0);
    expect(area(s.outline)).toBeGreaterThan(0);
    expect(Math.max(...s.outline.map((p) => p[0]))).toBeCloseTo(10, 9);
    expect(Math.max(...s.outline.map((p) => p[1]))).toBeCloseTo(28.5 + 12.5 + 20, 9);
    expect(bodyLength('flat', FLAT)).toBeCloseTo(122, 9);
    expect(bodyLength('plate', { L: 200 })).toBe(200);
  });
});
