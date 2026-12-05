import { describe, it, expect } from 'vitest';
import { jobText, heywood, runCardError } from './view';

const j = (state: any, extra = {}) => ({ state, i: 1, n: 4, rows: [], folder: null, error: null, template: 'plate', stopping: false, ...extra });

describe('jobText', () => {
  it('never claims ANSYS is ready', () => {
    expect(jobText(null)).toBe('Boşta · çözümde İTÜ VPN gerekir');
    expect(jobText(j('çözülüyor'))).toBe('Çözülüyor · 1/4');
    expect(jobText(j('çözülüyor', { stopping: true }))).toBe('Durduruluyor… (bu durum bitince)');
  });
  it('finished run of the other template reads as idle; a running one still shows', () => {
    expect(jobText(j('bitti'), 'tensile')).toBe('Boşta · çözümde İTÜ VPN gerekir');
    expect(jobText(j('bitti'), 'plate')).toBe('Bitti');
    expect(jobText(j('çözülüyor'), 'tensile')).toBe('Çözülüyor · 1/4');
  });
  it('stopping while ANSYS starts says so, not "this case"', () => {
    expect(jobText(j('ANSYS açılıyor', { stopping: true }))).toBe('Durduruluyor… (ANSYS açılınca)');
  });
  it('heywood', () => expect(heywood(0.2)).toBeCloseTo(2.512, 3));
});

describe('runCardError', () => {
  it('shows run errors only; general ones have their own line', () => {
    expect(runCardError({ message: 'Zaten bir çözüm sürüyor.', field: 'run' })).toBe('Zaten bir çözüm sürüyor.');
    expect(runCardError({ message: 'Beklenmeyen hata', field: 'genel' })).toBeNull();
    expect(runCardError(null)).toBeNull();
  });
});
