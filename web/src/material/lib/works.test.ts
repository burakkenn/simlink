import { describe, it, expect } from 'vitest';
import { ago, clearCurrent, currentWork, dropWork, saveWork, startedEmpty, workLabel, type Work } from './works';

const w = (over: Partial<Work> = {}): Work => ({
  id: 'a', title: '', savedAt: 0, view: -1, shared: { nu: 0.3, z_pct: null, alpha: null },
  specimens: [{ included: true, info: { name: 'Tensile_B_01.lis' } as never,
    own: { mode: 'force_extension', x_col: 'a', y_col: 'b', A0: 19.68, L0: 25, range: null, x2_col: null } }],
  ...over,
});

describe('workLabel', () => {
  it('unnamed: the file name is the title', () => {
    expect(workLabel(w())).toEqual({ title: 'Tensile_B_01.lis', sub: 'Kuvvet–Uzama · A₀ 19,68 mm²' });
  });
  it('named: the name, with the file underneath', () => {
    expect(workLabel(w({ title: 'B serisi' })).sub).toBe('Tensile_B_01.lis · Kuvvet–Uzama · A₀ 19,68 mm²');
  });
  it('a Workbench table: named as such, no mode and no A₀', () => {
    expect(workLabel(w({ table: { E: 70 } }))).toEqual({ title: 'Tensile_B_01.lis', sub: 'Workbench tablosu' });
  });
  it('an A₀ filled from the sizes is shown rounded', () => {
    const s = w().specimens[0];
    expect(workLabel(w({ specimens: [{ ...s, own: { ...s.own, A0: 40.322500000000005 } }] })).sub).toContain('A₀ 40,32 mm²');
  });
  it('several files: first one and the count', () => {
    const s = w().specimens[0];
    const many = w({ specimens: [s, { ...s, info: { name: 'B_02.lis' } as never }] });
    expect(workLabel(many)).toEqual({ title: 'Tensile_B_01.lis +1', sub: 'Kuvvet–Uzama · 2 numune' });
  });
});

describe('storage', () => {
  it('that is full or blocked never stops the work', () => {
    const no = () => { throw new DOMException('full', 'QuotaExceededError'); }, kv = { getItem: no, setItem: no, removeItem: no };
    saveWork(kv, w()); dropWork(kv, 'a'); clearCurrent(kv);
    expect([currentWork(kv), startedEmpty(kv)]).toEqual([null, false]);
  });
});

describe('ago', () => {
  const now = 10 * 86400000;
  it('reads like speech', () => {
    expect(ago(now - 20000, now)).toBe('az önce');
    expect(ago(now - 12 * 60000, now)).toBe('12 dk önce');
    expect(ago(now - 3 * 3600000, now)).toBe('3 sa önce');
    expect(ago(now - 30 * 3600000, now)).toBe('dün');
    expect(ago(now - 4 * 86400000, now)).toBe('4 gün önce');
  });
});
