import { describe, expect, it } from 'vitest';
import type { Body, PartView, Say } from './api';
import { factorText, floating, groupsOf, groupText, jointsOf, rowOf, sayBodies } from './bodies';
import { onlyOf, type PartScene } from './shape';

const body = (id: number, name: string, same = id): Body => ({ id, name, same, volume: 1, area: 1, size: [1, 1, 1] });
const bodies = [body(1, 'Taban'), body(2, 'Braket'), body(3, 'Cıvata 1'), body(4, ''), body(5, 'Cıvata 2', 3), body(6, '', 4)];
const pairs = ([[1, 2], [1, 4], [1, 6], [2, 3], [2, 5], [3, 4], [5, 6]] as const).map(([a, b]) => ({ a, b, area: 1 }));
const view = { bodies, pairs, faces: [{ id: 1, body: 1 }, { id: 2, body: 3 }] } as unknown as PartView;
const one = (s: number, factor: number | null = 2) => ({ code: 'holds' as const, s, edge: null, yield: 235, settled: true, factor });
const say: Say = { code: 'holds', factor: 1.36, yield: 235, settled: true, edge_higher: false, all_near: false, large: false, body: 2, edge: null,
  bodies: [one(18), one(172, 1.36), one(10), one(12), one(11), one(9)] };

describe('an assembly', () => {
  const groups = groupsOf(bodies);
  it('puts parts of one shape in one row', () => {
    expect(groups.map((g) => [groupText(g), g.ids])).toEqual([['Taban', [1]], ['Braket', [2]], ['Cıvata (2 adet)', [3, 5]], ['4. parça (2 adet)', [4, 6]]]);
  });
  it('puts joints between the same rows in one row', () => {
    expect(jointsOf(view, groups).map((j) => [j.name, j.pairs.length])).toEqual([['Taban – Braket', 1], ['Taban – 4. parça', 2], ['Braket – Cıvata', 2], ['Cıvata – 4. parça', 2]]);
  });
  it('knows what nothing holds', () => {
    expect(floating(view, [1], [])).toEqual([]);
    expect(floating(view, [1], [[1, 2], [2, 3], [2, 5]]).map((b) => b.id)).toEqual([2]);
    expect(floating(view, [1], [[1, 2], [1, 4], [1, 6]]).map((b) => b.id)).toEqual([2, 3, 4, 5, 6]);
  });
  it('shows the most stressed part of a row', () => {
    expect(rowOf(groups[2], say).s).toBe(11);
    expect([factorText(null), factorText(12), factorText(1.36)]).toEqual(['–', '10 kattan fazla', '1,36 kat']);
  });
  it('says which part decides and what the joints leave out', () => {
    expect(sayBodies(say, bodies, true).main).toBe('Dayanıyor. En çok zorlanan parça Braket: gerilmesi akmasının %73,2 kadarı.');
    expect(sayBodies(say, bodies, true).warn[0]).toContain('yapışık sayıldı');
    expect(sayBodies(say, bodies, false).warn[0]).toContain('sıkılması');
    for (const code of ['over', 'no_yield', 'sharp', 'rough', 'edge'] as const) expect(sayBodies({ ...say, code }, bodies, true).main).toContain('Braket');
  });
  it('colours only the parts that are asked for', () => {
    const scene = { kinds: ['vonmises', 'deform'], tris: new Uint32Array([0, 1, 2, 3, 4, 5]), group: new Uint32Array([1, 1, 1, 2, 2, 2]), max: { vonmises: 9, deform: 1 },
      peak: { vonmises: { point: 0, value: 9 }, deform: { point: 5, value: 1 } },
      frames: [{ values: { vonmises: Float32Array.of(9, 1, 1, 2, 7, 3), deform: Float32Array.of(0, 0, 0, 0, 0, 1) } }] } as unknown as PartScene;
    const only = onlyOf(scene, [2], 1);
    expect([[...only.tris], only.max.vonmises, only.peak.vonmises, only.only]).toEqual([[3, 4, 5], 7, { point: 4, value: 7 }, [2]]);
    const all = onlyOf(scene, null, 2);
    expect([all.tris.length, all.max.vonmises, all.peak.vonmises.point, all.only]).toEqual([6, 9, 4, undefined]);
  });
});
