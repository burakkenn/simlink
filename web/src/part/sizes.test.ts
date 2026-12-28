import { describe, expect, it, vi } from 'vitest';
import type { Face, PartView } from './api';
import { changed, changesOf, itemOf, likeOf, sizeText, Sizing } from './sizes.svelte';

const asked: Record<string, number>[] = [];
vi.mock('./api', () => ({
  partSizes: async (id: string, sizes: Record<string, number>) => { asked.push(sizes); await new Promise((go) => setTimeout(go, 5)); if (sizes.f2 === 99) throw new Error('no'); return { id, faces: [], edges: [], made: {} }; },
  partReach: async () => ({ low: 0, high: 50 }),
}));

const face = (id: number, kind: Face['kind'], dims: number[], area = 100): Face => ({ id, tags: [id], kind, dims, area, normal: null, center: [0, 0, 0] });
const file = { faces: [face(1, 'plane', [50, 8]), face(2, 'hole', [9]), face(3, 'hole', [9]), face(4, 'hole', [9], 300), face(5, 'inner', [6]), face(6, 'curved', [])] } as unknown as PartView;

describe('sizes of a part', () => {
  it('knows what a key stands for', () => {
    expect(itemOf(file, 'f1')).toMatchObject({ what: 'move', base: 0 });
    expect(itemOf(file, 'f2')).toMatchObject({ what: 'across', base: 9 });
    expect(itemOf(file, 'e1-2-0')).toMatchObject({ what: 'round', base: 0 });
    expect(itemOf(file, 'f6')).toBeNull();
    expect(itemOf(file, 'f99')).toBeNull();
  });
  it('holes as wide and as long are alike', () => {
    expect(likeOf(file, 'f2')).toEqual(['f2', 'f3']);
    expect(likeOf(file, 'f1')).toEqual(['f1']);
  });
  it('says what was changed', () => {
    expect(changesOf(file, { f2: 11, f3: 11, f5: 0, f1: -2.25 }).map((c) => [c.keys.length, c.name, c.text])).toEqual([
      [2, 'Delik Ø9 mm (2 tane)', 'Ø9 → Ø11'], [1, 'İç yuvarlatma R6 mm', 'R6 → keskin'], [1, 'Düz yüzey 50 × 8 mm', '2,25 mm içeri']]);
    expect(changesOf(file, { f2: 11, f3: 12 })).toHaveLength(2);
    expect(sizeText('move', 3)).toBe('+3 mm');
  });
  it('keeps a change that is on its way when the next one comes', async () => {
    const s = new Sizing(() => file, () => {});
    s.pick('f4');
    s.set(12);
    s.pick('f5');
    s.set(3);
    await vi.waitFor(() => expect(s.busy).toBe(false));
    expect(s.put).toEqual({ f4: 12, f5: 3 });
    s.undo(['f4']);
    await vi.waitFor(() => expect(s.busy).toBe(false));
    expect(s.put).toEqual({ f5: 3 });
  });
  it('a size that does not fit leaves the last good one', async () => {
    const s = new Sizing(() => file, () => {});
    s.pick('f2');
    s.set(11);
    await vi.waitFor(() => expect(s.busy).toBe(false));
    s.set(99);
    await vi.waitFor(() => expect(s.busy).toBe(false));
    expect(s.error).toBe('no');
    expect(s.put).toEqual({ f2: 11, f3: 11 });
    expect(s.value).toBe(11);
  });
});

describe('sizes: one after another', () => {
  it('one that does not fit does not spoil the next', async () => {
    const s = new Sizing(() => file, () => {});
    s.pick('f2', false);
    s.set(99);
    s.pick('f5');
    s.set(3);
    await vi.waitFor(() => expect(s.busy).toBe(false));
    expect(s.put).toEqual({ f5: 3 });
  });
  it('waits for what it was asked although another one is on its way, also of another part', async () => {
    const s = new Sizing(() => file, () => {});
    void s.open();
    expect(await s.load({ f5: 4 })).toBe(true);
    expect(s.put).toEqual({ f5: 4 });
    s.set(1);
    void s.load({ f4: 10 });
    s.clear();
    expect(await s.load({ f5: 2 })).toBe(true);
    expect(s.put).toEqual({ f5: 2 });
    await s.load({ f5: 5 }); // and again after everything has ended
    expect(s.put).toEqual({ f5: 5 });
  });
  it('one face of several alike can be chosen alone', () => {
    const s = new Sizing(() => file, () => {});
    s.pick('f2');
    expect(s.keys).toEqual(['f2', 'f3']);
    s.pick('f2', false);
    expect(s.keys).toEqual(['f2']);
  });
  it('a size as in the file is no change', () => {
    expect(changed(file, { f1: 0, f2: 9, f5: 3, 'e1-2-0': 0 })).toEqual({ f5: 3 });
  });
});
