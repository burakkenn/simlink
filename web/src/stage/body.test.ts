import { describe, expect, it } from 'vitest';
import { extrude, planform, skin, spin, turned, type Body } from './body';
import { plateShape, profile } from './shapes';

/** signed volume of a closed surface; positive only when every face looks outward */
function volume(b: Body): number {
  const p = b.geometry.getAttribute('position').array, ix = b.geometry.index!.array;
  let v = 0;
  for (let i = 0; i < ix.length; i += 3) {
    const [a, c, d] = [ix[i] * 3, ix[i + 1] * 3, ix[i + 2] * 3];
    v += p[a] * (p[c + 1] * p[d + 2] - p[c + 2] * p[d + 1]) - p[a + 1] * (p[c] * p[d + 2] - p[c + 2] * p[d])
      + p[a + 2] * (p[c] * p[d + 1] - p[c + 1] * p[d]);
  }
  return v / 6;
}
/** every vertex normal has length 1 and agrees with the faces it belongs to */
function normalsAgree(b: Body): boolean {
  const p = b.geometry.getAttribute('position').array, n = b.geometry.getAttribute('normal').array, ix = b.geometry.index!.array;
  for (let i = 0; i < ix.length; i += 3) {
    const [a, c, d] = [ix[i] * 3, ix[i + 1] * 3, ix[i + 2] * 3];
    const e = [0, 1, 2].map((k) => p[c + k] - p[a + k]), g = [0, 1, 2].map((k) => p[d + k] - p[a + k]);
    const f = [e[1] * g[2] - e[2] * g[1], e[2] * g[0] - e[0] * g[2], e[0] * g[1] - e[1] * g[0]];
    const l = Math.hypot(...f);
    if (l < 1e-6) continue;
    for (const q of [a, c, d]) {
      if (Math.abs(Math.hypot(n[q], n[q + 1], n[q + 2]) - 1) > 1e-4) return false;
      if ((f[0] * n[q] + f[1] * n[q + 1] + f[2] * n[q + 2]) / l < 0.7) return false;
    }
  }
  return true;
}

// half section 4 x 10 (x: radius) of two triangles, outline without the axis
const POINTS = new Float32Array([0, 0, 0, 4, 0, 0, 4, 10, 0, 0, 10, 0]);
const TRIS = new Uint32Array([0, 1, 2, 0, 2, 3]);
const EDGES = new Uint32Array([0, 1, 1, 2, 2, 3]);

describe('spin', () => {
  it('full turn: a closed cylinder facing out', () => {
    const b = spin(POINTS, TRIS, EDGES, false);
    expect(volume(b)).toBeCloseTo(Math.PI * 16 * 10, -1);
    expect(normalsAgree(b)).toBe(true);
  });
  it('cut: three quarters of it, closed by two section faces', () => {
    const b = spin(POINTS, TRIS, EDGES, true);
    expect(volume(b)).toBeCloseTo(0.75 * Math.PI * 16 * 10, -1);
    expect(normalsAgree(b)).toBe(true);
  });
  it('posing moves the same buffers', () => {
    const b = spin(POINTS, TRIS, EDGES, false);
    const { position, value } = b.geometry.attributes, index = b.geometry.index;
    b.pose(new Float32Array([0, 0, 0, -1, 0, 0, -1, 2, 0, 0, 2, 0]), new Float32Array([0, 0.5, 1, 0]));
    expect(b.geometry.attributes.position).toBe(position);
    expect(b.geometry.index).toBe(index);
    expect(b.top).toBeCloseTo(12);
    expect(b.halfX).toBeCloseTo(3);
    expect(Math.max(...(value.array as Float32Array))).toBe(1);
    expect(volume(b)).toBeCloseTo(Math.PI * 9 * 12, -1);
    b.pose(null, null); // back to the unloaded shape, the colours stay
    expect(b.top).toBe(10);
    expect(Math.max(...(value.array as Float32Array))).toBe(1);
  });
  it('plain round shape', () => {
    const p = { D: 12.7, d: 6.35, r: 1, Lc: 76.2, R: 6.35, Dg: 25.4 };
    const b = turned(profile('notched', p));
    expect(normalsAgree(b)).toBe(true);
    expect(b.top).toBeCloseTo(69.85, 3);
    expect(b.halfX).toBeCloseTo(12.7, 4);
  });
});

describe('extrude', () => {
  it('plate with a hole: closed, facing out, the right volume', () => {
    const b = planform(plateShape({ W: 50, L: 200, t: 5, d: 10 }));
    expect(volume(b)).toBeCloseTo((50 * 200 - Math.PI * 25) * 5, -2);
    expect(normalsAgree(b)).toBe(true);
    expect(b.halfZ).toBe(2.5);
  });
  it('a section with values on both faces', () => {
    const b = extrude(POINTS, TRIS, new Uint32Array([0, 1, 1, 2, 2, 3, 3, 0]), 2);
    expect(volume(b)).toBeCloseTo(80, 4);
    expect(normalsAgree(b)).toBe(true);
  });
});

describe('skin', () => {
  it('keeps the edges of a box sharp', () => {
    const c = new Float32Array([0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 0, 0, 1, 1, 0, 1, 1, 1, 1, 0, 1, 1]);
    const t = new Uint32Array([0, 2, 1, 0, 3, 2, 4, 5, 6, 4, 6, 7, 0, 1, 5, 0, 5, 4, 1, 2, 6, 1, 6, 5, 2, 3, 7, 2, 7, 6, 3, 0, 4, 3, 4, 7]);
    const b = skin(c, t);
    expect(b.geometry.getAttribute('position').count).toBe(24);
    expect(volume(b)).toBeCloseTo(1, 6);
    expect(normalsAgree(b)).toBe(true);
  });
});
