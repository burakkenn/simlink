import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';

vi.mock('./api', async (orig) => {
  const real = await orig<typeof import('./api')>();
  return { ...real, startRun: vi.fn(), runStatus: vi.fn(), stopRun: vi.fn(), countCases: vi.fn(),
    loadFile: vi.fn(), setCompare: vi.fn(), templates: vi.fn(),
    startCalib: vi.fn(), calibStatus: vi.fn(), stopCalib: vi.fn(), applyCalib: vi.fn(), refineRun: vi.fn() };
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

  it('refineMesh starts a refine and polls it like a run', async () => {
    const s = plate();
    m(api.refineRun).mockResolvedValue({ ...st('ANSYS açılıyor'), mode: 'refine' });
    m(api.runStatus).mockResolvedValueOnce({ ...st('bitti', 1), mode: 'refine' });
    await s.refineMesh();
    expect(s.busy).toBe(true);
    await vi.advanceTimersByTimeAsync(POLL_MS);
    expect(s.job?.state).toBe('bitti');
    m(api.refineRun).mockRejectedValue(new api.ApiError('Sıklaştırılacak bir durum yok.', 'run', 400));
    await s.refineMesh();
    expect(s.error).toEqual({ message: 'Sıklaştırılacak bir durum yok.', field: 'run' });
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

describe('comparison test card (notched)', () => {
  function three(): AppState {
    const s = new AppState();
    const p = (name: string, d: number) => ({ name, label: name, unit: 'mm', default: d, min: 0, max: 100 });
    s.templates = [
      { key: 'plate', title: 'Plaka', explanation_md: '', main_output: 'kt_net', params: [p('E', 210000)] },
      { key: 'tensile', title: 'Çekme', explanation_md: '', main_output: 'F_max', params: [p('D', 12.5)] },
      { key: 'notched', title: 'Çentikli çekme', explanation_md: '', main_output: 'F_max', params: [p('D', 12.7), p('r', 3.18), p('Lc', 76.2)] },
    ];
    s.selectTemplate('notched');
    return s;
  }
  const cmp = (r: number): api.CompareInfo => ({ curves: [{ name: 'a.csv', points: [[0, 0], [1, 10]] }], pull: 1,
    fills: { notched: { D: 12.7, r } }, missing: { notched: { Lc: 'varsayılan — testte yok' } } });
  beforeEach(() => { m(api.setCompare).mockReset(); });

  it('compare fills do not touch tensile boxes', async () => {
    const s = three();
    s.applyFills({ tensile: { D: 10 }, plate: { E: 200000 } }, { tensile: {}, plate: {} });
    m(api.setCompare).mockResolvedValue(cmp(3.18));
    await s.applyCompare();
    expect(s.bases.tensile.D).toBe(10);
    expect(s.origins.tensile).toEqual({ D: 'test' });
    expect(s.bases.notched).toMatchObject({ D: 12.7, r: 3.18 });
    expect(s.origins.notched).toEqual({ D: 'test', r: 'test' });
    expect(s.cmpCurves).toHaveLength(1);
  });

  it('material fills do not touch notched boxes', async () => {
    const s = three();
    m(api.setCompare).mockResolvedValue(cmp(1.52));
    await s.applyCompare();
    const keys = ['plate', 'tensile', 'flat'];
    s.applyFills({ tensile: { D: 10 }, plate: {} }, { tensile: {}, plate: {} }, keys);
    expect(s.bases.tensile.D).toBe(10);
    s.applyFills({}, {}, keys); // a failed material clears only its own templates
    expect(s.bases.notched.r).toBe(1.52);
    expect(s.origins.notched.r).toBe('test');
  });

  it('a box changed by hand survives a new comparison answer', async () => {
    const s = three();
    m(api.setCompare).mockResolvedValueOnce(cmp(3.18)).mockResolvedValueOnce(cmp(6.35));
    await s.applyCompare();
    s.setParam('r', 2);
    await s.applyCompare();
    expect(s.bases.notched.r).toBe(2);
    expect(s.origins.notched.r).toBe('elle');
  });

  it('a failed comparison clears its fills and curves', async () => {
    const s = three();
    m(api.setCompare).mockResolvedValueOnce(cmp(3.18)).mockRejectedValueOnce(new api.ApiError('bozuk', 'compare'));
    await s.applyCompare();
    await s.applyCompare();
    expect(s.origins.notched).toEqual({});
    expect(s.bases.notched.r).toBe(3.18);
    expect(s.cmpCurves).toEqual([]);
    expect(s.error?.field).toBe('compare');
  });

  it('a page (re)load tells the server the comparison card is empty', async () => {
    m(api.setCompare).mockResolvedValue({ curves: [], pull: null, fills: { notched: {} }, missing: { notched: {} } });
    m(api.templates).mockResolvedValue(three().templates);
    m(api.runStatus).mockResolvedValue(st('boşta'));
    await new AppState().init();
    expect(m(api.setCompare).mock.calls[0][0]).toEqual({ files: [], x_col: '', y_col: '', notch: { D: null, d: null, r: null, Le: null } });
  });

  it('a comparison file that fails to load is reported on the comparison card, by name', async () => {
    const s = three();
    s.error = { message: 'malzeme bozuk', field: 'file' };
    m(api.loadFile).mockRejectedValueOnce(new api.ApiError('Dosyada sayısal veri bulunamadı.', 'file'));
    await s.addCompareFile(new File(['x'], 'bos.csv'));
    expect(s.error).toEqual({ message: 'bos.csv: Dosyada sayısal veri bulunamadı.', field: 'compare' });
  });

  it('a good comparison file does not clear a material file error', async () => {
    const s = three();
    m(api.setCompare).mockResolvedValue(cmp(3.18));
    s.error = { message: 'malzeme bozuk', field: 'file' };
    m(api.loadFile).mockResolvedValueOnce({ file_id: 'f', name: 'a.csv', columns: ['u', 'k'], guess: [0, 1] });
    await s.addCompareFile(new File(['x'], 'a.csv'));
    expect(s.error?.field).toBe('file');
  });

  it('sends files, columns and notch sizes', async () => {
    const s = three();
    m(api.setCompare).mockResolvedValue(cmp(3.18));
    s.cmp = { ...s.cmp, files: [{ file_id: 'f1', name: 'a.csv', columns: ['u', 'k'], guess: [0, 1] }], x_col: 'u', y_col: 'k' };
    s.setNotch('D', 12.7);
    await vi.advanceTimersByTimeAsync(300);
    expect(m(api.setCompare).mock.calls[0][0]).toEqual({ files: ['f1'], x_col: 'u', y_col: 'k',
      notch: { D: 12.7, d: null, r: null, Le: null } });
  });
});


describe('ters çözüm', () => {
  const cs = (state: string, i = 0) => ({ state, i, max: 40, trials: [], best: null, old_pct: null, old_fd: [], new_fd: [],
    test_fd: [], old_table: [], new_table: [], error: null, folder: null, stale: false, stopping: false }) as any;
  beforeEach(() => { for (const f of [api.startCalib, api.calibStatus, api.stopCalib, api.applyCalib]) m(f).mockReset(); });

  it('startCalib polls until a final state', async () => {
    const s = new AppState();
    s.material = { id: 'a', E: 1, nu: 0.3, yield_stress: 300, source: 'a.csv', test_curve: null, fills: {}, missing: {} };
    m(api.startCalib).mockResolvedValue(cs('ANSYS açılıyor'));
    m(api.calibStatus).mockResolvedValueOnce(cs('çözülüyor', 3)).mockResolvedValueOnce(cs('bitti', 9));
    await s.startCalib();
    expect(s.calibBusy).toBe(true);
    await vi.advanceTimersByTimeAsync(POLL_MS);
    expect(s.calib?.i).toBe(3);
    await vi.advanceTimersByTimeAsync(POLL_MS);
    expect(s.calib?.state).toBe('bitti');
    await vi.advanceTimersByTimeAsync(POLL_MS * 3);
    expect(m(api.calibStatus)).toHaveBeenCalledTimes(2);
  });

  it('applyCalib swaps the material info but keeps the box fills', async () => {
    const s = new AppState();
    s.material = { id: 'a', E: 1, nu: 0.3, yield_stress: 300, source: 'a.csv', test_curve: null, fills: { tensile: { D: 10 } }, missing: {} };
    m(api.applyCalib).mockResolvedValue({ id: 'b', E: 1, nu: 0.3, yield_stress: 300, source: 'a.csv + ters çözüm (w=0.62)', test_curve: null });
    await s.applyCalib();
    expect(s.material?.source).toContain('ters çözüm') ;
    expect(s.material?.fills).toEqual({ tensile: { D: 10 } });
    expect(s.calibApplied).toBe(true);
  });

  it('a start error lands on the calibrate field', async () => {
    const s = new AppState();
    s.material = { id: 'a', E: 1, nu: 0.3, yield_stress: 300, source: 'a.csv', test_curve: null, fills: {}, missing: {} };
    m(api.startCalib).mockRejectedValue(new api.ApiError('Zaten bir çözüm sürüyor.', 'calibrate', 409));
    await s.startCalib();
    expect(s.error).toEqual({ message: 'Zaten bir çözüm sürüyor.', field: 'calibrate' });
  });
});

describe('model shape (Yuvarlak / Yassı)', () => {
  const P = (name: string, d: number) => ({ name, label: name, unit: 'mm', default: d, min: 0, max: 100 });
  function pair(): AppState {
    const s = new AppState();
    s.templates = [
      { key: 'plate', title: 'Plaka', explanation_md: '', main_output: 'kt_net', params: [P('d', 10)] },
      { key: 'tensile', title: 'Çekme', explanation_md: '', main_output: 'F_max', params: [P('D', 12.5)] },
      { key: 'notched', title: 'Çentikli', explanation_md: '', main_output: 'F_max', params: [P('d', 6)] },
      { key: 'flat', title: 'Yassı', explanation_md: '', main_output: 'F_max', params: [P('W', 12.5)] },
    ];
    s.selectTemplate('tensile');
    return s;
  }
  it('switching the model shape keeps what was typed in each shape', () => {
    const s = pair();
    s.setParam('D', 9);
    s.setModelShape('flat');
    expect(s.templateKey).toBe('flat');
    expect(s.modelShape).toBe('flat');
    s.setParam('W', 10);
    s.setModelShape('round');
    expect(s.templateKey).toBe('tensile');
    expect(s.base.D).toBe(9);
    s.setModelShape('flat');
    expect(s.base.W).toBe(10);
  });

  it('material fills reach the flat boxes too', () => {
    const s = pair();
    s.applyFills({ flat: { W: 12.7 } }, { flat: {} }, ['plate', 'tensile', 'flat']);
    s.setModelShape('flat');
    expect(s.base.W).toBe(12.7);
  });
});

describe('model shape: deferred fixes', () => {
  const P = (name: string, d: number) => ({ name, label: name, unit: 'mm', default: d, min: 0, max: 100 });
  const TPL: api.TemplateInfo[] = [
    { key: 'plate', title: 'Plaka', explanation_md: '', main_output: 'kt_net', params: [P('d', 10)] },
    { key: 'tensile', title: 'Çekme', explanation_md: '', main_output: 'F_max', params: [P('D', 12.5)] },
    { key: 'notched', title: 'Çentikli', explanation_md: '', main_output: 'F_max', params: [P('d', 6)] },
    { key: 'flat', title: 'Yassı', explanation_md: '', main_output: 'F_max', params: [P('W', 12.5)] },
  ];
  beforeEach(() => { for (const f of [api.templates, api.runStatus, api.calibStatus, api.setCompare]) m(f).mockReset(); });

  it('after a reload the tensile tab opens the shape of the last run', async () => {
    m(api.templates).mockResolvedValue(TPL);
    m(api.setCompare).mockResolvedValue({ curves: [], pull: null, fills: {}, missing: {} });
    m(api.runStatus).mockResolvedValue({ state: 'bitti', i: 1, n: 1, rows: [], folder: 'x', error: null,
      template: 'flat', stopping: false });
    m(api.calibStatus).mockRejectedValue(new Error('none'));
    const s = new AppState();
    await s.init();
    expect(s.tensileKey).toBe('flat');
    expect(s.templateKey).toBe('plate');
  });
});

describe('AppState: answers that come late or not at all', () => {
  const t0 = () => ({ ...plateCount, first_reason: 'old' });
  const plateCount = { count: 1, first_reason: null } as unknown as api.CaseCount;

  it('asks again after one lost answer about the run', async () => {
    const s = plate();
    s.job = st('çözülüyor');
    m(api.runStatus).mockRejectedValueOnce(new Error('gone')).mockResolvedValue(st('bitti', 2));
    await s.refreshJob();
    expect(s.error?.message).toBe('gone');
    await vi.advanceTimersByTimeAsync(POLL_MS + 10);
    expect(s.busy).toBe(false);
    expect(s.error).toBeNull();
  });
  it('asks again after one lost answer about the ters çözüm', async () => {
    const s = plate();
    s.calib = { state: 'çözülüyor' } as api.CalibStatus;
    m(api.calibStatus).mockReset().mockRejectedValueOnce(new Error('gone')).mockResolvedValue({ state: 'bitti' });
    await s.refreshCalib();
    await vi.advanceTimersByTimeAsync(POLL_MS + 10);
    expect(s.calib?.state).toBe('bitti');
  });
  it('an older count does not overwrite a newer one', async () => {
    const s = plate();
    let late!: (v: unknown) => void;
    m(api.countCases).mockReturnValueOnce(new Promise((r) => (late = r))).mockResolvedValue(plateCount);
    s.scheduleCount();
    await vi.advanceTimersByTimeAsync(1000);
    s.scheduleCount();
    await vi.advanceTimersByTimeAsync(1000);
    late(t0());
    await vi.advanceTimersByTimeAsync(1);
    expect(s.count).toEqual(plateCount);
  });
  it('a double press starts one run and one refine', async () => {
    const s = plate();
    m(api.runStatus).mockResolvedValue(st('çözülüyor'));
    for (const [f, go] of [[api.startRun, () => s.runStudy()], [api.refineRun, () => s.refineMesh()]] as const) {
      m(f).mockReset().mockImplementation(async () => { await Promise.resolve(); return st('çözülüyor'); });
      await Promise.all([go(), go()]);
      expect(f).toHaveBeenCalledTimes(1);
    }
    expect(s.error).toBeNull();
  });
  it('the columns follow the file that is left', () => {
    const s = plate(), of = (name: string, columns: string[]) => ({ file_id: name, name, columns, guess: [0, 1] }) as unknown as (typeof s.cmp.files)[number];
    s.cmp = { ...s.cmp, files: [of('a', ['Disp [mm]', 'Force [kN]']), of('b', ['Uzama', 'Kuvvet'])], x_col: 'Disp [mm]', y_col: 'Force [kN]' };
    s.removeCompareFile(0);
    expect([s.cmp.x_col, s.cmp.y_col]).toEqual(['Uzama', 'Kuvvet']);
  });
});
