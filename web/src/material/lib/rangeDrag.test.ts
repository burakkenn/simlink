import { describe, expect, it } from 'vitest';
import { apart, dragRange, keyRange, piece, stressAt } from './rangeDrag';

describe('dragRange', () => {
  it('moves one handle to the stress under the pointer, in whole MPa', () => {
    expect(dragRange([40, 160], 'lo', 72.6, 300)).toEqual([73, 160]);
    expect(dragRange([40, 160], 'hi', 120.4, 300)).toEqual([40, 120]);
  });
  it('the handles never cross', () => {
    expect(dragRange([40, 160], 'lo', 250, 300)).toEqual([159, 160]);
    expect(dragRange([40, 160], 'hi', -20, 300)).toEqual([40, 41]);
    let r: [number, number] = [40, 160];
    for (const s of [500, -500, 90, 91, 90.4, 1e9]) for (const h of ['lo', 'hi'] as const) { r = dragRange(r, h, s, 300); expect(r[0]).toBeLessThan(r[1]); }
  });
  it('stays inside the data', () => {
    expect(dragRange([40, 160], 'lo', -30, 300)).toEqual([0, 160]);
    expect(dragRange([40, 160], 'hi', 900, 300.7)).toEqual([40, 300]);
  });
});

describe('keyRange', () => {
  const press = (key: string, shiftKey = false, more = {}) => keyRange([40, 160], 'lo', { key, shiftKey, ctrlKey: false, altKey: false, metaKey: false, ...more }, 300);
  it('arrows: 1 MPa, with Shift 10', () => {
    expect([press('ArrowRight'), press('ArrowLeft'), press('ArrowUp'), press('ArrowDown')]).toEqual([[41, 160], [39, 160], [41, 160], [39, 160]]);
    expect([press('ArrowRight', true), press('ArrowLeft', true)]).toEqual([[50, 160], [30, 160]]);
  });
  it('the ends, as a browser slider has them', () => {
    expect([press('Home'), press('End'), press('PageUp')]).toEqual([[0, 160], [159, 160], [50, 160]]);
  });
  it('other keys and shortcuts are left alone', () => {
    expect([press('Tab'), press('a'), press('ArrowLeft', false, { altKey: true })]).toEqual([null, null, null]);
  });
});

describe('where the handles stand', () => {
  const strain = [0, 0.001, 0.002, 0.01], stress = [0, 100, 200, 250];
  it('on the measured curve, between its points', () => {
    expect(stressAt(strain, stress, 150)![0]).toBeCloseTo(0.0015, 9);
    expect(stressAt(strain, stress, 0)).toEqual([0, 0]);
    expect(stressAt(strain, stress, 400)).toEqual([0.01, 250]); // over the top: the highest point
    expect(stressAt([], [], 10)).toBeNull();
  });
  it('the first time the stress is reached, not on the way down', () => {
    expect(stressAt([0, 1, 2], [0, 100, 50], 75)![0]).toBeCloseTo(0.75, 9);
  });
  it('the piece between them', () => {
    const p = piece(strain, stress, [50, 225]);
    expect(p.map((q) => q[1])).toEqual([50, 100, 200, 225]);
  });
  it('close handles are held apart so that each can be taken', () => {
    expect(apart(500, 300, 28, 20, 600)).toEqual([500, 300]);
    expect(apart(401, 400, 28, 20, 600)).toEqual([414.5, 386.5]);
    expect(apart(600, 599, 28, 20, 600)).toEqual([600, 572]); // never under the axis
    expect(apart(21, 20, 28, 20, 600)).toEqual([48, 20]);
  });
});
