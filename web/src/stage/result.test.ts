import { describe, expect, it } from 'vitest';
import type { CaseRow, SceneFile } from '../lib/api';
import { stageLoad } from '../lib/curve';
import { CLOSE, decodeScene, frameAt, momentAt, poseAt, type Scene3D } from './result';

const b64 = (a: Float32Array | Uint32Array) =>
  btoa(String.fromCharCode(...new Uint8Array(a.buffer, a.byteOffset, a.byteLength)));
const f32 = (...v: number[]) => b64(new Float32Array(v));
const u32 = (...v: number[]) => b64(new Uint32Array(v));

const file = (over: Partial<SceneFile> = {}): SceneFile => ({
  v: 1, shape: 'revolve', thickness: null, n_points: 3, tris: u32(0, 1, 2), edges: u32(0, 1, 1, 2),
  points: f32(0, 0, 0, 4, 0, 0, 4, 10, 0), kinds: ['vonmises', 'deform'], max: { vonmises: 200, deform: 2 },
  frames: [
    { i: 4, u: f32(0, 0, 0, 0, 1, 0, 0, 1, 0), vonmises: f32(0, 100, 50), deform: f32(0, 1, 1) },
    { i: 10, u: f32(0, 0, 0, 0, 2, 0, -1, 2, 0), vonmises: f32(0, 200, 400), deform: f32(0, 2, 2) },
  ],
  ...over,
});
const pose = (s: Scene3D, kind: string, x: number) => {
  const u = new Float32Array(9), v = new Float32Array(3);
  poseAt(s, kind, x, u, v);
  return { u: [...u], v: [...v] };
};

describe('decodeScene', () => {
  it('reads the packed arrays', () => {
    const s = decodeScene(file());
    expect([...s.points]).toEqual([0, 0, 0, 4, 0, 0, 4, 10, 0]);
    expect([...s.tris]).toEqual([0, 1, 2]);
    expect([...s.edges]).toEqual([0, 1, 1, 2]);
    expect(s.frames.map((f) => f.i)).toEqual([4, 10]);
    expect([...s.frames[1].values.vonmises]).toEqual([0, 200, 400]);
  });
  it('turns the plate upright: ANSYS pulls it along x', () => {
    const s = decodeScene(file({ shape: 'plane', thickness: 5, points: f32(100, 0, 0, 100, 25, 0, -100, 25, 0),
      frames: [{ i: 0, u: f32(1, 0, 0, 1, -0.5, 0, -1, 0, 0), vonmises: f32(1, 2, 3), deform: f32(1, 1, 1) }] }));
    expect([...s.points].map((v) => v + 0)).toEqual([0, 100, 0, -25, 100, 0, -25, -100, 0]);
    expect([...s.frames[0].u].map((v) => v + 0)).toEqual([0, 1, 0, 0.5, 1, 0, 0, -1, 0]);
  });
  it('the scale ends at the largest value of all moments, also in a file that knows only the last one', () => {
    const s = decodeScene(file({ max: { vonmises: 200, deform: 2 }, frames: [
      { i: 4, u: f32(0, 0, 0, 0, 1, 0, 0, 1, 0), vonmises: f32(0, 650, 50), deform: f32(0, 1, 1) },
      { i: 10, u: f32(0, 0, 0, 0, 2, 0, -1, 2, 0), vonmises: f32(0, 200, 150), deform: f32(0, 2, 2) }] }));
    expect(s.max).toEqual({ vonmises: 650, deform: 2 });
    expect(pose(s, 'vonmises', 10).v[1]).toBeCloseTo(200 / 650);
  });
  it('refuses a file that does not add up', () => {
    expect(() => decodeScene(file({ n_points: 4 }))).toThrow();
    expect(() => decodeScene(file({ v: 2 as 1 }))).toThrow();
    expect(() => decodeScene(file({ frames: [] }))).toThrow();
    expect(() => decodeScene(file({ tris: u32(0, 1, 9) }))).toThrow();
  });
});

describe('the moment to draw', () => {
  /** elastic up to 4, a knee, then almost flat: [mm, N] */
  const curve: [number, number][] = [[0, 0], [0.02, 2000], [0.04, 4000], [0.06, 6000], [0.08, 8000], [0.1, 9000], [0.2, 9200], [0.4, 9500], [0.8, 10000], [1, 9800]];
  const at = (is: number[], q: number) => momentAt(is.map((i) => ({ i })), curve, q);
  const share = (is: number[], q: number) => { // of the way between the two moments around q
    const { x } = at(is, q), b = is.findIndex((i) => i > q), from = b > 0 ? is[b - 1] : 0;
    return (x - from) / (is[b] - from);
  };
  it('blends by elongation, not by the number of the point', () => {
    expect(share([4, 5, 8, 9], 7)).toBeCloseTo((0.4 - 0.1) / (0.8 - 0.1));
    expect(at([4, 5, 8, 9], 7).snapped).toBeNull();
    expect(share([4, 5, 8, 9], 1)).toBeCloseTo(0.25); // from the unloaded body
  });
  it('a point with its own moment shows exactly that', () => {
    for (const i of [4, 5, 8, 9]) expect(at([4, 5, 8, 9], i)).toEqual({ x: i, snapped: null });
    expect(at([4, 9], 0)).toEqual({ x: 0, snapped: null });
    expect(at([4, 8], 9)).toEqual({ x: 8, snapped: null }); // past the last one that stays
  });
  it('where a blend would miss the force, the nearest moment is shown as it is', () => {
    // between 1 and 7 a blend at point 4 has 3184 N instead of 8000; on the drawn curve 7 is nearer than 1
    expect(at([1, 7, 9], 4)).toEqual({ x: 7, snapped: 7 });
    expect(at([1, 7, 9], 2)).toEqual({ x: 1, snapped: 1 });
    expect(at([8, 9], 1)).toEqual({ x: 0, snapped: 0 }); // the unloaded body
  });
  it('the limit is below a colour band', () => {
    expect(CLOSE).toBeLessThan(1 / 9 / 2);
    const bent = (f: number): [number, number][] => [[0, 0], [1, f], [2, 10000]];
    expect(momentAt([{ i: 2 }], bent(5000 + 0.99 * CLOSE * 10000), 1).snapped).toBeNull();
    expect(momentAt([{ i: 2 }], bent(5000 + 1.01 * CLOSE * 10000), 1).snapped).toBe(2);
  });
  it('a place between two points, an elongation that stands still, a file longer than the curve: still a number', () => {
    expect(at([4, 5, 8, 9], 7.5).x).toBeGreaterThan(at([4, 5, 8, 9], 7).x);
    expect(momentAt([{ i: 1 }, { i: 3 }], [[0, 0], [1, 100], [1, 101], [1, 102]], 2).x).toBeLessThanOrEqual(3);
    expect(momentAt([{ i: 1 }, { i: 30 }], curve, 5)).toEqual({ x: 5, snapped: null });
    expect(momentAt([{ i: 0 }], [[0, 0]], 0)).toEqual({ x: 0, snapped: null });
  });
});

describe('curve and 3D file belong together', () => {
  // 65 points; the moments saved in between, elongation (mm), force (kN) and stress as a round specimen has them
  const saved = [[1, 0.02, 9.9, 97], [8, 0.13, 42.5, 348], [18, 0.5, 46.4, 382], [30, 1.7, 53.3, 488], [47, 5.1, 59.2, 587], [64, 7.1, 60.5, 662]];
  const curve = Array.from({ length: 65 }, (_, i): [number, number] => {
    const b = Math.max(0, saved.findIndex((s) => s[0] >= i)), [i0, x0, y0] = b ? saved[b - 1] : [0, 0, 0], [i1, x1, y1] = saved[b];
    const f = ((i - i0) / (i1 - i0)) ** 2; // the points are not evenly spaced in elongation
    return [x0 + f * (x1 - x0), y0 + f * (y1 - y0)];
  });
  const s = decodeScene(file({ max: { vonmises: 662, deform: 7.1 }, frames: saved.map(([i, dl, , mpa]) => (
    { i, u: f32(0, 0, 0, 0, 0, 0, 0, dl, 0), vonmises: f32(mpa, mpa / 2, 0), deform: f32(0, 0, dl) })) }));
  const row = { params: {}, status: 'tamam', outputs: { curve }, flags: [] } as unknown as CaseRow;
  const at = (pos: number | null) => pose(s, 'vonmises', stageLoad(row, 'notched', pos, s));
  it('the specimen is as long as the reading says, at every point of the curve', () => {
    curve.forEach(([dl], i) => expect(at(i).u[7]).toBeCloseTo(dl, 5));
  });
  it('the scrubber in the middle shows a lower stress and a shorter specimen than at the end', () => {
    const middle = at(32), end = at(null);
    expect(end.v[0]).toBe(1);
    expect(end.u[7]).toBeCloseTo(7.1);
    expect(middle.v[0]).toBeGreaterThan(0.7);
    expect(middle.v[0]).toBeLessThan(0.8);
    expect(middle.u[7]).toBeLessThan(0.35 * end.u[7]);
    expect(at(63).u[7]).toBeLessThan(end.u[7]); // not one point too early
    expect(at(64)).toEqual(end);
  });
});

describe('frameAt', () => {
  const s = decodeScene(file());
  it('hits saved frames exactly and blends between them', () => {
    expect(frameAt(s, 4)).toEqual({ a: 0, b: 1, f: 0 });
    expect(frameAt(s, 7)).toEqual({ a: 0, b: 1, f: 0.5 });
    expect(frameAt(s, 10)).toEqual({ a: 1, b: 1, f: 0 });
  });
  it('clamps at both ends; below the first frame it comes from the unloaded body (-1)', () => {
    expect(frameAt(s, 99)).toEqual({ a: 1, b: 1, f: 0 });
    expect(frameAt(s, Infinity)).toEqual({ a: 1, b: 1, f: 0 });
    expect(frameAt(s, 1)).toEqual({ a: -1, b: 0, f: 0.25 });
    expect(frameAt(s, -3)).toEqual({ a: -1, b: 0, f: 0 });
  });
  it('a first frame at index 0 has nothing below it: still a number', () => {
    const zero = { ...s, frames: [{ ...s.frames[0], i: 0 }, s.frames[1]] };
    expect(frameAt(zero, -3)).toEqual({ a: 0, b: 1, f: 0 });
  });
  it('the plate has one frame: 0..1 scales it', () => {
    const p = { ...s, frames: [{ ...s.frames[0], i: 0 }] };
    expect(frameAt(p, 0.3)).toEqual({ a: -1, b: 0, f: 0.3 });
    expect(frameAt(p, 7)).toEqual({ a: -1, b: 0, f: 1 });
  });
});

describe('poseAt', () => {
  it('gives real displacement and value / max, clamped', () => {
    const s = decodeScene(file());
    expect(pose(s, 'vonmises', 10)).toEqual({ u: [0, 0, 0, 0, 2, 0, -1, 2, 0], v: [0, 0.5, 1] });
    expect(pose(s, 'vonmises', 7)).toEqual({ u: [0, 0, 0, 0, 1.5, 0, -0.5, 1.5, 0], v: [0, 0.375, 0.5625] });
    expect(pose(s, 'deform', 2)).toEqual({ u: [0, 0, 0, 0, 0.5, 0, 0, 0.5, 0], v: [0, 0.25, 0.25] });
  });
  it('an unknown kind or an all-zero scale paints nothing', () => {
    const s = decodeScene(file({ max: { vonmises: 0, deform: 2 }, frames: [{ i: 10, u: f32(0, 0, 0, 0, 2, 0, -1, 2, 0), vonmises: f32(0, 0, 0), deform: f32(0, 2, 2) }] }));
    expect(pose(s, 'vonmises', 10).v).toEqual([0, 0, 0]);
    expect(pose(s, 'plastic', 10).v).toEqual([0, 0, 0]);
  });
  it('plate: the largest move is drawn as 5 % of the length, values are not exaggerated', () => {
    const s = decodeScene(file({ shape: 'plane', thickness: 5, points: f32(100, 0, 0, 100, 25, 0, -100, 25, 0),
      frames: [{ i: 0, u: f32(0.02, 0, 0, 0.02, 0, 0, -0.01, 0, 0), vonmises: f32(200, 100, 50), deform: f32(0.02, 0.02, 0.01) }] }));
    const full = pose(s, 'vonmises', 1), half = pose(s, 'vonmises', 0.5);
    expect(full.u[1]).toBeCloseTo(10, 4);
    expect(half.u[1]).toBeCloseTo(5, 4);
    expect(full.v).toEqual([1, 0.5, 0.25]);
    expect(half.v).toEqual([0.5, 0.25, 0.125]);
  });
});
