import { afterEach, describe, expect, it } from 'vitest';
import { showLang } from './i18n.svelte';
import { runDate, runExtra, runName, runResult } from './runs';
import type { RunInfo } from './api';

const run = (over: Partial<RunInfo> = {}): RunInfo => ({ folder: 'x', name: '20261217-154600_flat', label: '17 Ara 15:46', template: 'flat',
  n: 1, n_ok: 1, summary: 'F_max 34.9 kN', note: '', ...over });
afterEach(() => showLang('tr'));

describe('a run in the list', () => {
  it('its specimen, date and result, in both languages', () => {
    const say = () => [runName(run()), runDate(run()), runResult(run())];
    expect(say()).toEqual(['Çekme, yassı', '17 Aralık 15:46', '34,9 kN']);
    showLang('en');
    expect(say()).toEqual(['Tensile, flat', '17 December 15:46', '34.9 kN']);
  });
  it('the four specimens have four names', () => {
    expect((['plate', 'tensile', 'flat', 'notched'] as const).map((template) => runName(run({ template }))))
      .toEqual(['Delikli plaka', 'Çekme, yuvarlak', 'Çekme, yassı', 'Çentikli çekme']);
  });
  it('a second run of the same second, and a name that is no date', () => {
    expect(runDate(run({ name: '20260105-090742-2_plate' }))).toBe('5 Ocak 09:07');
    expect(runDate(run({ name: 'x', label: '5 Oca 09:07' }))).toBe('5 Oca 09:07');
  });
  it('ranges, large forces and Kt; nothing solved: nothing said', () => {
    expect(runResult(run({ summary: 'Kt 2.13–2.73' }))).toBe('Kt 2,13–2,73');
    expect(runResult(run({ summary: 'F_max 1.24e+03 kN' }))).toBe('1240 kN');
    expect(runResult(run({ summary: '' }))).toBe('');
  });
  it('cases when there are several or one failed, and the notes', () => {
    expect(runExtra(run())).toBe('');
    expect(runExtra(run({ n: 4, n_ok: 4 }))).toBe('4 durum');
    expect(runExtra(run({ n: 1, n_ok: 0 }))).toBe('1 durum · 0 tamam');
    const all = run({ n: 4, n_ok: 3, note: 'd taraması · ters çözüm var' });
    expect(runExtra(all)).toBe('4 durum · 3 tamam · d taraması · ters çözüm var');
    showLang('en');
    expect(runExtra(all)).toBe('4 cases · 3 solved · d sweep · includes inverse analysis');
    expect(runExtra(run({ n: 1, n_ok: 0 }))).toBe('1 case · 0 solved');
  });
});
