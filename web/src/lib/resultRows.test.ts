import { describe, expect, it } from 'vitest';
import type { CaseRow } from './api';
import { crackText, inverseText, meshText, resultRows } from './resultRows';

const row = (over: Partial<CaseRow>) => ({ status: 'tamam', outputs: {}, flags: [], mesh: [{ level: 0, value: 1 }, { level: 1, value: 1 }], mesh_level: 1, mesh_change_pct: 0.1, ...over }) as unknown as CaseRow;

describe('rows of the result', () => {
  it('the plate has no crack, only smooth specimens a ters çözüm', () => {
    expect(resultRows('plate', true)).toEqual(['mesh', 'table']);
    expect(resultRows('notched', true)).toEqual(['mesh', 'crack', 'table']);
    expect(resultRows('flat', true)).toEqual(['mesh', 'crack', 'table', 'inverse']);
    expect(resultRows('tensile', false)).toEqual(['mesh', 'crack', 'table']);
  });
  it('the mesh is only called settled when nothing moves', () => {
    expect(meshText(row({}))).toEqual({ text: '2. adımda oturdu ✓', bad: false });
    expect(meshText(row({ mesh: [], mesh_level: null }))).toEqual({ text: 'yok', bad: false });
    for (const over of [{ flags: ['ağ yetersiz'] }, { flags: ['ağ yakınsamadı'] }, { flags: ['yerel değer oturmadı'] }, { mesh_change_pct: null },
      { mesh: [{ level: 0, value: 1, local: { epeq_max: null } }, { level: 1, value: 1, local: { epeq_max: 0.2 } }] }]) {
      expect(meshText(row(over as never)).bad).toBe(true);
      expect(meshText(row(over as never)).text).not.toContain('✓');
    }
  });
  it('crack', () => {
    expect(crackText(row({}), undefined).text).toBe('hesaplanmadı');
    expect(crackText(row({ outputs: { eps_f: 0.51234 } }), 'test').text).toBe('ε_f = 0.5123');
    expect(crackText(row({ outputs: { F_max: 1 } }), 'test')).toEqual({ text: 'bulunamadı', bad: true });
    expect(crackText(row({ outputs: { eps_max: 0 } }), 'test').text).toBe('değerlendirilemedi');
    expect(crackText(row({ outputs: { crack_dl: 0.4 } }), 'manual').text).toBe('0.4 mm uzamada');
    expect(crackText(row({ outputs: { F_max: 1 } }), 'manual').text).toBe('sınıra ulaşılamadı');
    // never solved: "not reached" would read as safe
    for (const mode of ['test', 'manual'] as const) for (const status of ['geçersiz', 'hata']) expect(crackText(row({ status: status as never }), mode).text).toBe('hesaplanmadı');
    // the solver's 0: the plastic strain could not be read, so nothing is known about the limit
    expect(crackText(row({ outputs: { eps_max: 0 } }), 'manual')).toEqual({ text: 'değerlendirilemedi', bad: true });
    expect(crackText(row({ outputs: { eps_max: 0.2 } }), 'manual')).toEqual({ text: 'sınıra ulaşılamadı', bad: false });
  });
  it('ters çözüm', () => {
    const c = (over: object, busy = false) => ({ calib: { state: 'bitti', i: 3, max: 40, best: null, ...over }, calibBusy: busy, calibApplied: false, error: null }) as never;
    expect(inverseText(c({})).text).toBe('yapılmadı');
    expect(inverseText(c({ state: 'çözülüyor' }, true)).text).toBe('sürüyor · 3/40');
    expect(inverseText(c({ best: {} })).text).toBe('hazır');
    expect(inverseText(c({ best: {}, stale: true }))).toEqual({ text: 'malzeme değişti', bad: true });
    expect(inverseText(c({ best: { worse: true } })).text).toBe('daha iyisi bulunamadı');
    expect(inverseText(c({ state: 'hata' })).bad).toBe(true);
  });
});
