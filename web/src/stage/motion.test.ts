import { describe, expect, it } from 'vitest';
import { newMotion, revealing, spring, step, sway, type Scenario } from './motion';

const run = (s: Scenario, ms: ReturnType<typeof newMotion>[], seconds: number) => {
  for (let t = 0; t < seconds; t += 0.008) step(ms, s, 0.008);
};
const base: Scenario = {
  mode: 'pick', active: 2, facing: 2, width: 10, narrow: false, calm: false, turned: false, held: false, height: 900, coloured: false,
};
const three = () => [0, 1, 2].map((i) => newMotion(i, i === 0 ? 1.4 : 0));

describe('spring', () => {
  it('settles on its target', () => {
    const s = { x: 0, v: 0 };
    for (let i = 0; i < 400; i++) spring(s, 2, 75, 14.5, 0.008, false);
    expect(s.x).toBeCloseTo(2, 4);
    expect(s.v).toBeCloseTo(0, 3);
  });
  it('calm jumps straight to the target', () => {
    const s = { x: 0, v: 5 };
    spring(s, 2, 75, 14.5, 0.008, true);
    expect(s).toEqual({ x: 2, v: 0 });
  });
});

describe('step', () => {
  it('floats while picking and choosing sizes, never on a result', () => {
    const ms = three();
    run(base, ms, 3);
    expect(ms[2].float.x).toBeGreaterThan(0.9);
    run({ ...base, mode: 'sizes' }, ms, 3);
    expect(ms[2].float.x).toBeCloseTo(0.6, 1);
    run({ ...base, mode: 'result' }, ms, 5);
    ms.forEach((m) => expect(m.float.x).toBeCloseTo(0, 3));
    expect(Math.abs(sway(ms[2], 1.3, 2, false).bob)).toBeLessThan(1e-3);
    expect(ms[2].swing.x).toBeCloseTo(0, 3);
  });

  it('calm: everything is in place after one step and nothing sways', () => {
    const ms = three();
    step(ms, { ...base, mode: 'sizes', calm: true }, 0.008);
    expect(ms[2].x.x).toBeCloseTo(-2); // left of the panel
    expect(sway(ms[2], 1.3, 2, true)).toEqual({ bob: 0, tilt: 0, lean: 0, yaw: 0 });
    expect(ms[2].swing).toEqual({ x: 0, v: 0 });
  });

  it('the others leave the screen, each on its own side, and come back for the next pick', () => {
    for (const [width, narrow] of [[10, false], [3, true]] as const) {
      const ms = three();
      run({ ...base, width, narrow, active: 1, facing: 1, mode: 'sizes' }, ms, 3);
      expect(ms[0].x.x).toBeLessThan(-width / 2 - 1.6); // 1.6: half of the widest specimen
      expect(ms[2].x.x).toBeGreaterThan(width / 2 + 1.6);
      run({ ...base, width, narrow, active: 1, facing: 1 }, ms, 3);
      ms.forEach((m) => expect(Math.abs(m.x.x)).toBeLessThan(width / 2));
    }
  });

  it('a turned specimen keeps its angle and slows down; an untouched one faces the viewer', () => {
    const ms = three();
    run({ ...base, mode: 'sizes' }, ms, 3);
    expect(ms[2].yaw.x).toBeCloseTo(-0.38, 2);
    ms[2].yaw.v = 4;
    run({ ...base, mode: 'sizes', turned: true }, ms, 4);
    expect(ms[2].yaw.x).toBeGreaterThan(1);
    expect(Math.abs(ms[2].yaw.v)).toBeLessThan(0.01);
  });

  it('colours spread over about a second and leave faster; calm shows them at once', () => {
    const m = newMotion(0, 0);
    revealing(m, true, 0.3, false);
    expect(m.reveal).toBeGreaterThan(0.2);
    expect(m.reveal).toBeLessThan(0.8);
    revealing(m, true, 5, false);
    const full = m.reveal;
    revealing(m, false, 0.1, false);
    expect(m.reveal).toBeLessThan(full);
    revealing(m, true, 0.001, true);
    expect(m.reveal).toBe(full);
    revealing(m, false, 0.001, true);
    expect(m.reveal).toBe(0);
  });
});

it.each([500, 700, 900, 1200])('the chosen specimen stands whole between the bar and the buttons, %i px high', (height) => {
  const all = three(), seen = 2 * 12 * Math.tan(Math.PI / 12); // units over the height
  for (let i = 0; i < 1500; i++) step(all, { ...base, mode: 'result', height }, 0.008);
  const { y, scale } = all[2], half = (4.6 * scale.x) / 2, px = (u: number) => (0.5 - u / seen) * height;
  expect(px(y.x + half)).toBeGreaterThan(76);
  expect(px(y.x - half)).toBeLessThan(height - 68);
});
