import { describe, expect, it } from 'vitest';
import type { Change, PartView, Tried } from './api';
import { careOf, changeText, howOf, nameOf, placeOf, weakOf, whyOf } from './doctorWords';

const c = (what: Change['what'], old: number, now: number, axis = [1, 0, 0], keys = ['f1'], face = 1): Change => ({ what, keys, face, old, new: now, axis });
const q = (changes: Change[], s: number, volume: number, more: Partial<Tried> = {}): Tried => ({ changes, sizes: {}, volume, s, u: 1, code: 'holds', factor: 2, settled: true, edge_higher: false, ...more });
const face = (id: number, kind = 'plane', dims = [50, 56]) => ({ id, kind, dims, area: 1, normal: [1, 0, 0], center: [0, 0, 0], body: 1 });
const view = { size: [70, 50, 70], faces: [face(1), face(2, 'plane', [30, 20])] } as unknown as PartView;
const now = q([], 100, 1000);

describe('Parça doktoru', () => {
  it('names the place and the size', () => {
    expect([c('wall', 8, 10), c('wall', 8, 10, [0, 0, 1]), c('extent', 70, 62), c('extent', 50, 44, [0, -1, 0]), c('extent', 70, 62, [0, 0, 1])].map((x) => placeOf(x, view)))
      .toEqual(['Dik duvar', 'Yatay duvar', 'Uzunluk', 'Genişlik', 'Yükseklik']);
    expect([c('wall', 8, 10), c('round', 6, 10), c('edge', 0, 4.5), c('hole', 9, 7)].map(changeText)).toEqual(['8 → 10 mm', 'R6 → R10', 'keskin → R4,5', 'Ø9 → Ø7']);
    expect(placeOf(c('hole', 9, 7, undefined, ['f1', 'f2']), view)).toBe('Delikler (2 tane)');
  });
  it('tells two upright walls apart', () => {
    const a = c('wall', 8, 10), b = c('wall', 5, 6, [0, 1, 0], ['f2'], 2);
    expect(nameOf(q([a, c('round', 6, 10)], 1, 1), view, [a, b])).toBe('Dik duvar (50 × 56) + İç köşe');
  });
  it('says how much at each end', () => {
    expect(howOf(c('extent', 50, 44, [0, 1, 0], ['f1', 'f2']))).toBe('İki ucundan da 3 mm alınır.');
    expect(howOf(c('extent', 70, 62))).toBe('Bir ucundan 8 mm alınır.');
    expect(howOf(c('wall', 8, 10))).toBe('Bir yüzüne 2 mm eklenir, öbür yüzü yerinde kalır.');
  });
  it('explains with what was solved', () => {
    expect(whyOf(q([c('round', 6, 10)], 80, 1010), now)).toBe('Köşe yumuşayınca gerilme tek çizgide toplanmıyor. En yüksek gerilme %20 düşüyor.');
    expect(whyOf(q([c('round', 6, 10), c('wall', 8, 6)], 80, 900), now)).toBe('Bu değişiklikler birlikte işe yarıyor. En yüksek gerilme %20 düşüyor, parça da %10 hafifliyor.');
    expect(whyOf(q([c('extent', 70, 62)], 101, 900), now)).toBe('Buradan malzeme almak en yüksek gerilmeyi neredeyse değiştirmiyor. Parça %10 hafifliyor.');
    expect(whyOf(q([c('wall', 8, 6)], 150, 900), now)).toBe('Burası yük taşıyor: parça %10 hafifliyor ama en yüksek gerilme %50 artıyor.');
    expect(whyOf(q([c('hole', 9, 7)], 99, 1005), now)).toBe('En yüksek gerilmeyi neredeyse değiştirmiyor.');
  });
  it('warns', () => {
    expect(careOf(q([c('wall', 8, 10)], 1, 1))).toEqual([]);
    expect(careOf(q([c('hole', 9, 7)], 1, 1, { settled: false }))).toHaveLength(2);
  });
  it('says where it is weak', () => {
    const f = face(3, 'inner', [6]) as never;
    expect(weakOf({ face: f, sharp: false, wall: null }).where).toBe('İç yuvarlatma R6 mm');
    expect(weakOf({ face: f, sharp: true, wall: null }).where).toBe('keskin bir iç köşe');
  });
});
