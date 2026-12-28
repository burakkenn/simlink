import { describe, expect, it, vi } from 'vitest';
import type { PartView, Sizes } from './api';
import { firstBox, problemOf, Range, stepsOf } from './range.svelte';
import { itemOf, Sizing } from './sizes.svelte';
import { saySweep } from './words';

vi.mock('./api', () => ({
  partSizes: async (id: string) => ({ id, faces: [], edges: [], made: {} }),
  partReach: async () => ({ low: 0.5, high: 40 }),
  partFits: async (_: string, __: Sizes, ___: string[], values: number[]) => ({ fits: values.map((v) => v < 30) }),
}));
const file = { id: 'p', faces: [{ id: 2, tags: [2], kind: 'hole', dims: [12], area: 100, normal: null, center: [0, 0, 0] }] } as unknown as PartView;
const box = (a: number | null, b: number | null, n: number | null) => ({ keys: ['f2'], a, b, n });

describe('a range of sizes', () => {
  it('has evenly spread sizes with both ends', () => {
    expect(stepsOf(box(5, 15, 5))).toEqual([5, 7.5, 10, 12.5, 15]);
    expect(stepsOf(box(1, 2, 4))).toEqual([1, 1.3333, 1.6667, 2]);
    expect(stepsOf(box(-3, 3, 3))).toEqual([-3, 0, 3]);
  });
  it('says what is wrong with the boxes', () => {
    expect(problemOf(box(5, null, 5))).toContain('yaz');
    for (const n of [1, 21, 2.5]) expect(problemOf(box(5, 15, n))).toContain('2 ile 20');
    for (const b of [5, 4]) expect(problemOf(box(5, b, 5))).toContain('büyük');
    expect(stepsOf(box(5, 4, 5))).toEqual([]);
    expect(problemOf(box(5, 15, 20))).toBeNull();
  });
  it('starts around the size it has, as far as it goes', () => {
    const hole = itemOf(file, 'f2')!;
    expect(firstBox(hole, ['f2'], 12, { low: 0.5, high: 16 })).toEqual({ keys: ['f2'], a: 6, b: 16, n: 5 });
    expect(problemOf(firstBox({ ...hole, what: 'round' }, ['e1-2-0'], 0, null))).toBeNull();
    expect(problemOf(firstBox({ ...hole, what: 'move' }, ['f1'], 0, null))).toBeNull();
  });
  it('asks whether every size fits', async () => {
    const sizing = new Sizing(() => file, () => {}), r = new Range(() => file, sizing);
    r.from({ keys: ['f2'], values: [10, 20, 40] });
    expect(r.steps).toEqual([10, 25, 40]);
    expect(r.checking).toBe(true);
    r.check();
    await vi.waitFor(() => expect(r.checking).toBe(false));
    expect(r.bad).toBe('Ø40 bu parçaya sığmıyor; aralığı daralt.');
    r.set({ b: 20 });
    r.check();
    await vi.waitFor(() => expect(r.checking).toBe(false));
    expect(r.bad).toBeNull();
    expect(r.sizes(15)).toEqual({ f2: 15 });
  });
  it('is summed up in one sentence', () => {
    expect(saySweep(['holds', 'holds'], 2)).toMatchObject({ main: 'Bütün ölçülerde dayanıyor.', bad: false, amber: false, warn: [] });
    expect(saySweep(['holds', 'over', 'over'], 3)).toMatchObject({ main: '3 ölçünün 1 tanesi dayanıyor.', amber: true });
    expect(saySweep(['over', 'over'], 2)).toMatchObject({ bad: true, amber: false });
    expect(saySweep(['holds', 'rough'], 3).warn).toHaveLength(2);
    expect(saySweep(['no_yield'], 1).main).toContain('Akma gerilmesi girilmedi');
  });
});

describe('a range on a small part', () => {
  it('a new rounding that cannot grow to 1 mm still gets a range that rises', () => {
    const b = firstBox({ key: 'e1-2-0', what: 'round', base: 0, name: '', face: null }, ['e1-2-0'], 0, { low: 0, high: 0.8 });
    expect(problemOf({ ...b, n: 3 })).toBeNull();
    expect(b.b).toBeLessThanOrEqual(0.8);
  });
});
