import { describe, expect, it } from 'vitest';
import { bestWay, decodeLive, highest, liveScene, lookRound, nice, paint, shares, unit, worstWay, type LiveFile, type Pin, type Way } from './live';
import type { PartShape } from './shape';
import { sayLive } from './words';

const b64 = (a: ArrayBufferView) => Buffer.from(a.buffer, a.byteOffset, a.byteLength).toString('base64');
/** three points: the first feels X (100 MPa of sxx per 1000 N), the second Y (200 of syy), the third Z (300 of sxz, so 300√3) */
const s = new Int16Array(54), u = new Int16Array(27);
s[0] = 100; s[18 + 3 + 1] = 200; s[36 + 15 + 2] = 300;
u[0] = 5; u[9 + 3 + 1] = 7; u[18 + 6 + 2] = 9;
const six = [1e4, 0, 0, 0, 0, 0, 0, 4e4, 0, 0, 0, 0, 0, 0, 27e4, 0, 0, 0];
const file: LiveFile = { v: 1, level: 2, N: 1000, E: 70000, n: 3, points: b64(new Float32Array([1, 2, 3, 4, 5, 6, 7, 8, 9])), tris: b64(new Uint32Array([0, 1, 2])),
  s: b64(s), s_step: 1, u: b64(u), u_step: 0.01, watch: { at: b64(new Uint32Array([0, 1, 2])), m: b64(new Float32Array(six)) }, edge: null,
  move: { at: b64(new Uint32Array([0, 1, 2])), m: b64(new Float32Array([25e-4, 0, 0, 0, 0, 0, 0, 49e-4, 0, 0, 0, 0, 0, 0, 81e-4, 0, 0, 0])) } };
const shape = { middle: [1, 2, 3] } as PartShape;

describe('Canlı dene', () => {
  const d = decodeLive(file, shape);
  it('reads the file and stands it upright', () => {
    expect([...d.points]).toEqual([0, 0, -0, 3, 3, -3, 6, 6, -6]);
    expect(() => decodeLive({ ...file, n: 4 }, shape)).toThrow();
    expect(() => decodeLive({ ...file, watch: { ...file.watch!, at: b64(new Uint32Array([0, 1, 3])) } }, shape)).toThrow();
  });
  it('sums the directions and scales with the load and the stiffness', () => {
    const scene = liveScene(d), dir = unit([0.6, 0, -0.8]);
    paint(d, scene, dir, 2000, 0.5);
    const { values, u: moved } = scene.frames[0];
    expect(Array.from(values.vonmises, (v) => Math.round(v * 100) / 100)).toEqual([120, 0, 831.38]); // 0.8 · 2 · 300 √3
    expect(Array.from(moved, (v) => Number(v.toFixed(4)) + 0)).toEqual([0.03, 0, 0, 0, 0, 0, 0, -0.072, 0]); // z of the file is up
    expect(scene.peak.deform.point).toBe(2);
    expect(highest(d.watch, dir)).toEqual({ value: expect.closeTo(415.69, 1), point: 2 });
  });
  it('finds the worst and the strongest direction', () => {
    expect(Math.abs(worstWay(d.watch)[2])).toBeCloseTo(1, 6);
    const slant = worstWay({ at: new Uint32Array(1), m: new Float32Array([25, 36, 0, -30, 0, 0]) }); // (5, −6, 0)
    expect(Math.abs(slant[0] * 5 - slant[1] * 6) / Math.sqrt(61)).toBeCloseTo(1, 6);
    expect(Math.abs(worstWay({ at: new Uint32Array(1), m: new Float32Array([5, 4, 4, 0, 3, 0]) })[1])).toBeCloseTo(Math.SQRT1_2, 4);
    const dots = lookRound(d.watch), best = bestWay(d.watch, dots), low = highest(d.watch, best).value;
    expect(dots).toHaveLength(560);
    expect(low).toBeLessThanOrEqual(Math.min(...dots.map((q) => q.peak)));
    expect(low).toBeCloseTo(1 / Math.sqrt(1 / 1e4 + 1 / 4e4 + 1 / 27e4), 0); // where all three are alike
  });
  it('a pin in a hole: another load the other way round, and not the same stress', () => {
    const pin: Pin = [[1, 0, 0], [0, 1, 0], [0, 0, 1]], half = Math.SQRT1_2, dir: Way = [half, half, 0];
    expect(shares(undefined, dir)).toEqual(dir);
    expect(shares(pin, dir).map((v) => Number(v.toFixed(9)) + 0)).toEqual([half, half, 0, 1, 0, 1, -1, 0].map((v) => Number(v.toFixed(9))));
    expect(shares(pin, [0, 0, -1]).map((v) => v + 0)).toEqual([0, 0, -1, 0, 0, 0, 0, 0]);
    // one point: 100 MPa of sxx from X, and 100 from the load that presses the hole apart
    const one = new Int16Array(48), m = new Float32Array(36);
    one[0] = one[18] = 100; m[0] = 1e4; m[3] = 1e4; m[21] = 1e4; // (0,0), (0,3), (3,3) of the 8 × 8
    const spot = { at: b64(new Uint32Array(1)), m: b64(m) };
    const p = decodeLive({ ...file, v: 2, pin, n: 1, points: b64(new Float32Array(3)), tris: b64(new Uint32Array(3)), s: b64(one), u: b64(new Int16Array(24)), watch: spot, move: spot }, shape);
    expect(highest(p.watch, [1, 0, 0]).value).toBeCloseTo(200, 6);
    expect(highest(p.watch, [-1, 0, 0]).value).toBeCloseTo(0, 6);
    const scene = liveScene(p);
    paint(p, scene, [1, 0, 0], 500, 1);
    expect(scene.frames[0].values.vonmises[0]).toBeCloseTo(100, 4);
    expect(worstWay(p.watch)[0]).toBeGreaterThan(0.999);
    expect(lookRound(p.watch).some((q, i, all) => i % 2 === 0 && Math.abs(q.peak - all[i + 1].peak) > 50)).toBe(true);
    expect(() => decodeLive({ ...file, pin }, shape)).toThrow();
  });
  it('ends the slider at a round number', () => expect([1500, 6000, 0.3, 1000, 2100].map(nice).map((v) => Number(v.toPrecision(6)))).toEqual([2000, 10000, 0.5, 1000, 5000]));
  it('never says more than is known', () => {
    const q = { stress: 100, edge: 0, sy: 276, carries: 5, settled: true, large: false, changed: false };
    expect(sayLive(q)).toEqual({ main: 'Dayanıyor.', bad: false, amber: false, warn: [] });
    expect(sayLive({ ...q, stress: 200 })).toMatchObject({ main: 'Dayanıyor, ama pay az.', amber: true });
    expect(sayLive({ ...q, stress: 300 })).toMatchObject({ main: 'Bu yönde akıyor.', bad: true });
    expect(sayLive({ ...q, edge: 300 })).toMatchObject({ main: 'Kenardan uzakta dayanıyor.', amber: true, warn: [expect.stringMatching(/300 MPa/)] });
    expect(sayLive({ ...q, settled: false })).toMatchObject({ main: 'Ağ yetersiz, kesin karar verme.', amber: true });
    expect(sayLive({ ...q, sy: null }).main).toMatch(/^Akma gerilmesi girilmedi/);
    expect(sayLive({ ...q, changed: true }).warn).toHaveLength(1);
  });
});
