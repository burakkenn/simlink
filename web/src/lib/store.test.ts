import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';

vi.mock('./api', async (orig) => {
  const real = await orig<typeof import('./api')>();
  return { ...real, startRun: vi.fn(), runStatus: vi.fn(), stopRun: vi.fn(), countCases: vi.fn(),
    loadSample: vi.fn(), loadFile: vi.fn(), setMaterial: vi.fn() };
});

import * as api from './api';
import { AppState, POLL_MS } from './store.svelte';

const st = (state: api.JobState, i = 0): api.JobStatus => ({
  state, i, n: 2, rows: [], folder: null, error: null, template: 'plate', stopping: false,
});
const m = (f: unknown) => f as ReturnType<typeof vi.fn>;

function plate(): AppState {
  const s = new AppState();
  s.templates = [{ key: 'plate', title: 'Plaka', explanation_md: '', main_output: 'kt_net',
    params: [{ name: 'd', label: 'd', unit: 'mm', default: 10, min: 1, max: 90 }] }];
  s.selectTemplate('plate');
  return s;
}

beforeEach(() => {
  vi.useFakeTimers();
  for (const f of [api.startRun, api.runStatus, api.stopRun, api.countCases]) m(f).mockReset();
});
afterEach(() => vi.useRealTimers());

describe('AppState', () => {
  it('selectTemplate fills base from defaults', () => {
    expect(plate().base).toEqual({ d: 10 });
  });

  it('keeps each template sweep when switching back and forth', () => {
    const s = plate();
    s.templates = [...s.templates, { key: 'tensile', title: 'Çekme', explanation_md: '', main_output: 'F_max', params: [] }];
    s.toggleSweep('d');
    s.selectTemplate('tensile');
    expect(s.sweep).toEqual({});
    s.selectTemplate('plate');
    expect(s.sweep).toEqual({ d: [5, 20, 5] });
  });

  it('runStudy polls until a final state, then stops polling', async () => {
    const s = plate();
    m(api.startRun).mockResolvedValue(st('ANSYS açılıyor'));
    m(api.runStatus).mockResolvedValueOnce(st('çözülüyor', 1)).mockResolvedValueOnce(st('bitti', 2));
    await s.runStudy();
    expect(s.busy).toBe(true);
    await vi.advanceTimersByTimeAsync(POLL_MS);
    expect(s.job?.i).toBe(1);
    await vi.advanceTimersByTimeAsync(POLL_MS);
    expect(s.job?.state).toBe('bitti');
    expect(s.busy).toBe(false);
    await vi.advanceTimersByTimeAsync(POLL_MS * 3);
    expect(m(api.runStatus)).toHaveBeenCalledTimes(2);
  });

  it('a refused start shows the error and does not poll', async () => {
    const s = plate();
    m(api.startRun).mockRejectedValue(new api.ApiError('Önce malzemeyi yükle.', 'material', 422));
    await s.runStudy();
    expect(s.error).toEqual({ message: 'Önce malzemeyi yükle.', field: 'material' });
    await vi.advanceTimersByTimeAsync(POLL_MS * 2);
    expect(m(api.runStatus)).not.toHaveBeenCalled();
  });

  it('resumes polling for a job already running when the page opens', async () => {
    const s = plate();
    m(api.runStatus).mockResolvedValueOnce(st('çözülüyor', 1)).mockResolvedValueOnce(st('bitti', 2));
    await s.refreshJob();
    expect(s.busy).toBe(true);
    await vi.advanceTimersByTimeAsync(POLL_MS);
    expect(s.job?.state).toBe('bitti');
  });
});

describe('specimen fills', () => {
  function both(): AppState {
    const s = new AppState();
    s.templates = [
      { key: 'plate', title: 'Plaka', explanation_md: '', main_output: 'kt_net',
        params: [{ name: 'E', label: 'E', unit: 'MPa', default: 210000, min: 1, max: 1e6 },
                 { name: 'd', label: 'd', unit: 'mm', default: 10, min: 1, max: 90 }] },
      { key: 'tensile', title: 'Çekme', explanation_md: '', main_output: 'F_max',
        params: [{ name: 'D', label: 'D', unit: 'mm', default: 12.5, min: 6, max: 20 },
                 { name: 'R', label: 'R', unit: 'mm', default: 10, min: 1, max: 50 }] }];
    s.selectTemplate('tensile');
    return s;
  }

  it('fills every template, also one not opened yet', () => {
    const s = both();
    s.applyFills({ tensile: { D: 10 }, plate: { E: 200000 } }, { tensile: { R: 'varsayılan — testte yok' }, plate: {} });
    expect(s.base).toEqual({ D: 10, R: 10 });
    expect(s.bases.plate).toEqual({ E: 200000, d: 10 });
    expect(s.origins.tensile).toEqual({ D: 'test' });
    expect(s.missing.tensile).toEqual({ R: 'varsayılan — testte yok' });
  });

  it('never overwrites a box the user changed', () => {
    const s = both();
    s.applyFills({ tensile: { D: 10 }, plate: {} }, { tensile: {}, plate: {} });
    s.setParam('D', 8);
    s.applyFills({ tensile: { D: 11 }, plate: {} }, { tensile: {}, plate: {} });
    expect(s.base.D).toBe(8);
    expect(s.origins.tensile.D).toBe('elle');
  });

  it('a material without the value drops the "testten" label and restores the default', () => {
    const s = both();
    s.applyFills({ tensile: { D: 10 }, plate: {} }, { tensile: {}, plate: {} });
    s.applyFills({}, {});
    expect(s.origins.tensile).toEqual({});
    expect(s.base.D).toBe(12.5); // the box must not keep an old test value labelled "varsayılan"
  });

  it('run request says where each box came from', () => {
    const s = both();
    s.applyFills({ tensile: { D: 10 }, plate: {} }, { tensile: { R: 'varsayılan — testte yok' }, plate: {} });
    expect(s.req().sources).toEqual({ D: 'testten', R: 'varsayılan — testte yok' });
    s.setParam('R', 12);
    expect(s.req().sources).toEqual({ D: 'testten', R: 'elle' });
  });
});


describe('material loading', () => {
  const info = (is_sample: boolean): api.LoadInfo => ({ file_id: 'f', name: 'a.csv', columns: ['x', 'y'], guess: [0, 1], is_sample,
    defaults: { specimen: is_sample ? { shape: 'round', D: 10, L0: 50, width: null, thickness: null, Lc: null, R: null, Dg: null } : null } });
  const mat = (D: number): api.MaterialInfo => ({ E: 200000, nu: 0.3, yield_stress: 300, source: 's', test_curve: null,
    fills: { tensile: { D }, plate: {} }, missing: { tensile: {}, plate: {} } });
  function tensile(): AppState {
    const s = new AppState();
    s.templates = [{ key: 'tensile', title: 'Çekme', explanation_md: '', main_output: 'F_max',
      params: [{ name: 'D', label: 'D', unit: 'mm', default: 12.5, min: 6, max: 20 }] }];
    s.selectTemplate('tensile');
    return s;
  }
  beforeEach(() => { for (const f of [api.loadSample, api.loadFile, api.setMaterial]) m(f).mockReset(); });

  it("the sample's specimen never carries over to the user's own file", async () => {
    const s = tensile();
    m(api.loadSample).mockResolvedValue(info(true));
    m(api.setMaterial).mockResolvedValue(mat(10));
    await s.loadSample();
    expect(s.spec.D).toBe(10);
    m(api.loadFile).mockResolvedValue(info(false));
    await s.loadFile(new File(['x'], 'a.csv'));
    expect(s.spec.D).toBeNull();
    expect(s.spec.L0).toBeNull();
  });

  it('an older, slower answer never overwrites a newer one', async () => {
    const s = tensile();
    s.file = info(false);
    let slow!: (v: api.MaterialInfo) => void;
    m(api.setMaterial).mockReturnValueOnce(new Promise((r) => (slow = r))).mockResolvedValueOnce(mat(11));
    const first = s.applyMaterial();
    await s.applyMaterial();
    slow(mat(9));
    await first;
    expect(s.base.D).toBe(11);
    expect(s.material?.fills.tensile.D).toBe(11);
  });

  it('a failed material clears its fills', async () => {
    const s = tensile();
    s.file = info(false);
    m(api.setMaterial).mockResolvedValueOnce(mat(10)).mockRejectedValueOnce(new api.ApiError('bozuk', 'material'));
    await s.applyMaterial();
    await s.applyMaterial();
    expect(s.origins.tensile).toEqual({});
    expect(s.base.D).toBe(12.5);
  });
});

describe('sources of swept boxes', () => {
  it('a swept box is recorded as "tarama"', () => {
    const s = new AppState();
    s.templates = [{ key: 'plate', title: 'Plaka', explanation_md: '', main_output: 'kt_net',
      params: [{ name: 'E', label: 'E', unit: 'MPa', default: 210000, min: 1, max: 1e6 }] }];
    s.selectTemplate('plate');
    s.applyFills({ plate: { E: 200000 } }, { plate: {} });
    s.toggleSweep('E');
    expect(s.req().sources).toEqual({ E: 'tarama' });
  });
});
