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

import { pictureUrl, caseLabel, PICTURE_LABELS } from './view';

const row = (params: Record<string, number>, pictures?: Record<string, string>) =>
  ({ params, status: 'tamam', outputs: {}, reference: null, ref_error_pct: null, mesh_change_pct: null, flags: [], message: '', pictures }) as any;

describe('pictures', () => {
  it('url names the run so a new run never shows an old image', () => {
    expect(pictureUrl('C:/runs/a b', 'case_001_vonmises.png')).toBe('/api/run/picture/case_001_vonmises.png?run=C%3A%2Fruns%2Fa%20b');
  });
  it('case label lists only the parameters that change', () => {
    const rows = [row({ d: 5, W: 50 }), row({ d: 15, W: 50 })];
    expect(caseLabel(rows, 1)).toBe('Durum 2 — d=15');
    expect(caseLabel([row({ d: 5 })], 0)).toBe('Durum 1');
  });
  it('labels every kind', () => {
    expect(Object.keys(PICTURE_LABELS).sort()).toEqual(['deform', 'plastic', 'vonmises']);
  });
});

import { paramBadge } from './view';

describe('paramBadge', () => {
  it('says where a box value came from', () => {
    expect(paramBadge('test', undefined)).toEqual({ text: 'testten', warn: false });
    expect(paramBadge('elle', 'varsayılan — testte yok')).toEqual({ text: 'elle', warn: false });
    expect(paramBadge(undefined, 'varsayılan — test yassı')).toEqual({ text: 'varsayılan — test yassı', warn: true });
    expect(paramBadge(undefined, undefined)).toBeNull();
  });
});

describe('TEMPLATE_NAMES', () => {
  it('names the three tabs', async () => {
    const { TEMPLATE_NAMES } = await import('./view');
    expect(TEMPLATE_NAMES).toEqual({ plate: 'Delikli plaka', tensile: 'Çekme numunesi', notched: 'Çentikli çekme' });
  });
});
