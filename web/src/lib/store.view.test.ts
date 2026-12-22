/** Which screen of Simülasyon is open: pick → sizes → result, with a page of the side panel on top. */
import { beforeEach, afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('./api', async (orig) => {
  const real = await orig<typeof import('./api')>();
  return { ...real, templates: vi.fn(), startRun: vi.fn(), runStatus: vi.fn(), countCases: vi.fn(), setCompare: vi.fn(),
    calibStatus: vi.fn(), openRun: vi.fn(), refineRun: vi.fn(), runCurves: vi.fn(), backRun: vi.fn(), listRuns: vi.fn(), fitMaterial: vi.fn() };
});
vi.mock('./theme', () => ({ saveStep: vi.fn() }));

import * as api from './api';
import { AppState, POLL_MS } from './store.svelte';
import { material as malzeme } from '../material/lib/store.svelte';

const m = (f: unknown) => f as ReturnType<typeof vi.fn>;
const row = { params: { d: 7 }, status: 'tamam', outputs: {}, flags: [] } as unknown as api.CaseRow;
const job = (state: api.JobState, template: api.TemplateKey = 'plate', rows = state === 'bitti' ? [row] : []): api.JobStatus =>
  ({ state, i: 0, n: 1, rows, folder: null, error: null, template, stopping: false });
const template = (key: api.TemplateKey): api.TemplateInfo => ({ key, title: key, explanation_md: '', main_output: 'F_max',
  params: [{ name: 'd', label: 'd', unit: 'mm', default: 10, min: 1, max: 90 }] });
const ALL = (['plate', 'tensile', 'flat', 'notched'] as const).map(template);

beforeEach(() => {
  vi.useFakeTimers();
  for (const f of [api.templates, api.startRun, api.runStatus, api.countCases, api.setCompare, api.calibStatus, api.openRun, api.refineRun, api.runCurves, api.backRun, api.listRuns, api.fitMaterial]) m(f).mockReset();
  m(api.templates).mockResolvedValue(ALL);
  m(api.runStatus).mockResolvedValue({ ...job('boşta'), template: null });
  m(api.calibStatus).mockResolvedValue({ state: 'boşta' });
  m(api.setCompare).mockResolvedValue({ curves: [], fills: {}, missing: {} });
});
afterEach(() => vi.useRealTimers());

/** Simülasyon open on the sizes of the plate */
function sizes(): AppState {
  const s = new AppState();
  s.templates = ALL;
  s.selectTemplate('plate');
  s.step = 'sim';
  s.show('sizes');
  return s;
}
/** solves; `meanwhile` happens while ANSYS works */
async function solve(s: AppState, end: api.JobStatus, meanwhile = () => {}) {
  m(api.startRun).mockResolvedValue(job('çözülüyor'));
  m(api.runStatus).mockResolvedValue(end);
  await s.runStudy();
  expect(s.busy).toBe(true);
  meanwhile();
  await vi.advanceTimersByTimeAsync(POLL_MS);
  expect(s.busy).toBe(false);
}

describe('a run finishes', () => {
  it('opens the result', async () => {
    const s = sizes();
    await solve(s, job('bitti'));
    expect(s.view).toBe('result');
  });
  it('a stopped run with solved cases opens it too', async () => {
    const s = sizes();
    await solve(s, job('durduruldu', 'plate', [row]));
    expect(s.view).toBe('result');
  });
  it('a run that brought nothing stays on the sizes, where Çöz and its error are', async () => {
    const s = sizes();
    await solve(s, job('hata'));
    expect(s.view).toBe('sizes');
  });
  it('never pulls the user away from the pick screen', async () => {
    const s = sizes();
    await solve(s, job('bitti'), () => s.show('pick'));
    expect(s.view).toBe('pick');
  });
  it('never pulls the user away from Malzeme', async () => {
    const s = sizes();
    await solve(s, job('bitti'), () => s.setStep('mat'));
    expect(s.step).toBe('mat');
    expect(s.view).toBe('sizes');
  });
  it('another specimen on screen: its sizes stay', async () => {
    const s = sizes();
    await solve(s, job('bitti'), () => s.selectTemplate('notched'));
    expect(s.templateKey).toBe('notched');
    expect(s.view).toBe('sizes');
  });
  it('a finer mesh asked for on a page leaves that page open', async () => {
    const s = sizes();
    s.show('result');
    s.openPage('mesh');
    m(api.refineRun).mockResolvedValue(job('çözülüyor'));
    m(api.runStatus).mockResolvedValue(job('bitti'));
    await s.refineMesh();
    await vi.advanceTimersByTimeAsync(POLL_MS);
    expect([s.view, s.page]).toEqual(['result', 'mesh']);
  });
});

describe('a run finishes while a page of the sizes is open', () => {
  it('the page stays, and closing it leads to the result', async () => {
    const s = sizes();
    expect(s.backTo).toBe('sizes');
    await solve(s, job('bitti'), () => s.openPage('sweep'));
    expect([s.view, s.page]).toEqual(['sizes', 'sweep']);
    expect(s.backTo).toBe('result'); // what the link at the top says
    s.closePage();
    expect([s.view, s.page]).toEqual(['result', null]);
    s.show('sizes'); // only once
    s.openPage('more');
    s.closePage();
    expect(s.view).toBe('sizes');
  });
  it('Escape does the same', async () => {
    const s = sizes();
    await solve(s, job('bitti'), () => s.openPage('more'));
    expect(s.back()).toBe(true);
    expect([s.view, s.page]).toEqual(['result', null]);
  });
  it('a run that brought nothing leads back to the sizes', async () => {
    const s = sizes();
    await solve(s, job('hata'), () => s.openPage('more'));
    s.closePage();
    expect(s.view).toBe('sizes');
  });
  it('leaving by another way forgets it', async () => {
    const s = sizes();
    await solve(s, job('bitti'), () => s.openPage('more'));
    s.show('pick');
    s.show('sizes');
    s.openPage('more');
    s.closePage();
    expect(s.view).toBe('sizes');
  });
});

describe('a run fails while a page of the sizes is open', () => {
  it('is said on that page until it is closed', async () => {
    const s = sizes();
    await solve(s, job('hata'), () => s.openPage('more'));
    expect(s.failedHere).toBe(true);
    s.closePage();
    expect(s.failedHere).toBe(false);
    s.openPage('more');
    expect(s.failedHere).toBe(false);
  });
  it('or until a new run starts', async () => {
    const s = sizes();
    await solve(s, job('hata'), () => s.openPage('more'));
    m(api.startRun).mockResolvedValue(job('çözülüyor'));
    await s.runStudy();
    expect(s.failedHere).toBe(false);
  });
  it('not for a run of another specimen, and not when it brought results', async () => {
    const s = sizes();
    await solve(s, job('hata', 'notched'), () => s.openPage('more'));
    expect(s.failedHere).toBe(false);
    await solve(s, job('bitti'), () => s.openPage('more'));
    expect(s.failedHere).toBe(false);
  });
  it('also when some cases were solved before; closing the page still leads to the result', async () => {
    const s = sizes();
    await solve(s, job('hata', 'plate', [row]), () => s.openPage('more'));
    expect([s.failedHere, s.view, s.backTo]).toEqual([true, 'sizes', 'result']);
    s.closePage();
    expect([s.failedHere, s.view]).toEqual([false, 'result']);
  });
});

describe('the error of Çatlak başlangıcı', () => {
  const wrong = (mode: 'test' | 'manual') => {
    const s = sizes();
    s.selectTemplate('notched');
    s.frac = { mode, eps: null };
    s.error = { message: 'x', field: 'fracture' };
    return s;
  };
  const file = { file_id: 'a' } as unknown as AppState['cmp']['files'][number];
  it('goes when its settings change', () => {
    for (const next of [{ mode: 'off', eps: null }, { mode: 'manual', eps: 0.5 }] as const) {
      const s = wrong('manual');
      s.frac = next;
      expect(s.error).toBeNull();
    }
  });
  it('another error stays then', () => {
    const s = wrong('manual');
    s.error = { message: 'x', field: 'compare' };
    s.frac = { mode: 'off', eps: null };
    expect(s.error).not.toBeNull();
  });
  it('goes when the missing test is accepted', async () => {
    const s = wrong('test');
    s.cmp = { ...s.cmp, files: [file] };
    await s.applyCompare();
    expect(s.error).toBeNull();
  });
  it('stays when no test is there, or the limit is typed by hand', async () => {
    const s = wrong('test');
    await s.applyCompare();
    expect(s.error?.field).toBe('fracture');
    const byHand = wrong('manual');
    byHand.cmp = { ...byHand.cmp, files: [file] };
    await byHand.applyCompare();
    expect(byHand.error?.field).toBe('fracture');
  });
  it('goes when the sweep it complained about changes', () => {
    const s = wrong('test');
    s.sweep = {};
    expect(s.error).toBeNull();
  });
});

describe('Karşılaştır', () => {
  it('from the sizes opens the result, where the grey curve is', async () => {
    const s = sizes();
    m(api.runCurves).mockResolvedValue({ template: 'plate', label: 'x', curves: [{ name: 'a', points: [[0, 1]] }] });
    await s.compareRun({ template: 'plate', folder: 'x' } as api.RunInfo);
    expect(s.view).toBe('result');
    s.removeOverlay(); // it was all there was to see
    expect([s.overlay, s.view]).toEqual([null, 'sizes']);
  });
  it('a run without curves opens no empty result', async () => {
    const s = sizes();
    m(api.runCurves).mockResolvedValue({ template: 'plate', label: 'x', curves: [] });
    await s.compareRun({ template: 'plate', folder: 'x' } as api.RunInfo);
    expect(s.view).toBe('sizes');
  });
});

describe('selectTemplate', () => {
  it('the case count of another template is not shown for this one', () => {
    const s = sizes();
    s.count = { n: 3, n_invalid: 1, first_reason: 'x' };
    s.selectTemplate('notched');
    expect(s.count).toBeNull();
  });
  it('another template opens its sizes and closes the page', () => {
    const s = sizes();
    s.show('result');
    s.openPage('table');
    s.selectTemplate('notched');
    expect([s.view, s.page]).toEqual(['sizes', null]);
  });
  it('the same template keeps its result', () => {
    const s = sizes();
    s.job = job('bitti');
    s.show('result');
    s.selectTemplate('plate');
    expect(s.view).toBe('result');
    expect(s.job?.rows).toHaveLength(1);
  });
  it('choosing on the pick screen stays there, Yuvarlak / Yassı too', () => {
    const s = sizes();
    s.show('pick');
    s.selectTemplate('tensile');
    s.setModelShape('flat');
    expect([s.view, s.templateKey]).toEqual(['pick', 'flat']);
  });
});

describe('back (Escape)', () => {
  it('closes the page, then result → sizes → pick', () => {
    const s = sizes();
    s.show('result');
    s.openPage('mesh');
    const seen = [];
    for (let i = 0; i < 5; i++) { seen.push([s.back(), s.view, s.page]); }
    expect(seen).toEqual([[true, 'result', null], [true, 'sizes', null], [true, 'pick', null], [false, 'pick', null], [false, 'pick', null]]);
  });
  it('a page over the sizes goes back to the sizes', () => {
    const s = sizes();
    s.openPage('more');
    s.closePage();
    expect([s.view, s.page]).toEqual(['sizes', null]);
  });
});

describe('opening the app', () => {
  it('starts on the pick screen', async () => {
    const s = new AppState();
    expect(s.started).toBe(false);
    await s.init();
    expect([s.started, s.view, s.templateKey]).toEqual([true, 'pick', 'plate']);
  });
  it.each(['çözülüyor', 'bitti'] as const)('a job that is "%s" with solved cases opens on its own result', async (state) => {
    m(api.runStatus).mockResolvedValue(job(state, 'flat', [row]));
    const s = new AppState();
    await s.init();
    expect([s.view, s.templateKey, s.tensileKey]).toEqual(['result', 'flat', 'flat']);
  });
  it('a job that has solved nothing yet opens on its own sizes, where its progress is', async () => {
    m(api.runStatus).mockResolvedValue(job('çözülüyor', 'flat'));
    const s = new AppState();
    await s.init();
    expect([s.view, s.templateKey, s.tensileKey]).toEqual(['sizes', 'flat', 'flat']);
  });
  it('starts even when the server gives no answer', async () => {
    m(api.templates).mockRejectedValue(new Error('x'));
    m(api.runStatus).mockRejectedValue(new Error('x'));
    const s = new AppState();
    await s.init();
    expect([s.started, s.view]).toEqual([true, 'pick']);
  });
  it('without the templates a last run cannot be shown', async () => {
    m(api.templates).mockRejectedValue(new Error('x'));
    m(api.runStatus).mockResolvedValue(job('bitti', 'tensile'));
    const s = new AppState();
    await s.init();
    expect(s.view).toBe('pick');
    await vi.advanceTimersByTimeAsync(1000);
    expect(api.countCases).not.toHaveBeenCalled();
  });
  it('an old run opened from Geçmiş shows its result', async () => {
    const s = sizes();
    m(api.openRun).mockResolvedValue(job('bitti', 'notched'));
    await s.openRun({ template: 'notched', folder: 'x' } as api.RunInfo);
    expect([s.view, s.templateKey]).toEqual(['result', 'notched']);
  });
});

describe('Geçmiş', () => {
  const asked = { base: { d: 10, W: 50 }, sweep: { d: [5, 15, 2] as [number, number, number] }, fracture: { mode: 'manual', eps_f: 0.4 }, material: 'm1' };
  it('a run that kept what it was asked for matches again after it is opened', async () => {
    const s = sizes();
    s.material = { id: 'x', digest: 'm1' } as api.MaterialInfo;
    m(api.openRun).mockResolvedValue({ ...job('bitti', 'tensile', [{ ...row, params: { d: 5, W: 50 } } as api.CaseRow]), inputs: asked });
    await s.openRun({ template: 'tensile', folder: 'x' } as api.RunInfo);
    expect([s.base.d, s.sweep, s.frac]).toEqual([10, asked.sweep, { mode: 'manual', eps: 0.4 }]);
    expect(s.offersResult).toBe(true);
    s.material = { id: 'y', digest: 'm2' } as api.MaterialInfo;
    expect(s.offersResult).toBe(false);
  });
  it('an older run fills the boxes as before', async () => {
    const s = sizes();
    s.frac = { mode: 'manual', eps: 0.4 };
    m(api.openRun).mockResolvedValue(job('bitti', 'tensile', [{ ...row, params: { d: 5 } } as api.CaseRow]));
    await s.openRun({ template: 'tensile', folder: 'x' } as api.RunInfo);
    expect([s.base.d, s.sweep, s.frac.mode, s.offersResult]).toEqual([5, {}, 'manual', false]);
  });
  it('comparing a run without a curve says so and keeps the comparison there was', async () => {
    const s = sizes(), had = { template: 'plate', label: 'a', folder: 'a', curves: [{ name: 'Kt', points: [[0.2, 2.5]] }] };
    s.overlay = had as unknown as typeof s.overlay;
    s.historyOpen = true;
    m(api.runCurves).mockResolvedValue({ template: 'plate', label: 'b', curves: [] });
    await s.compareRun({ template: 'plate', folder: 'b' } as api.RunInfo);
    expect([s.overlay?.folder, s.view, s.error]).toEqual(['a', 'sizes', null]);
    expect(s.historyError).toContain('karşılaştırılacak eğri yok'); // said in the list, where the button is
    m(api.runCurves).mockResolvedValue({ template: 'plate', label: 'c', curves: had.curves } as unknown as api.RunCurves);
    await s.compareRun({ template: 'plate', folder: 'c' } as api.RunInfo);
    expect([s.overlay?.folder, s.historyError]).toEqual(['c', null]);
  });
});

describe('what was typed before an old run is opened', () => {
  const typed = { d: [1, 2, 3] as [number, number, number] };
  const old = (d: number, sweep = {}, eps = 0.9) => ({ base: { d }, sweep, fracture: { mode: 'manual', eps_f: eps }, material: null });
  const open = async (s: AppState, template: api.TemplateKey, inputs?: api.JobStatus['inputs']) => {
    m(api.openRun).mockResolvedValue({ ...job('bitti', template), old: 'x', inputs });
    await s.openRun({ template, folder: 'x' } as api.RunInfo);
  };
  const back = async (s: AppState, latest: api.JobStatus) => { m(api.backRun).mockResolvedValue(latest); await s.backToLatest(); };
  /** the notched specimen with typed values, solved */
  const work = () => {
    const s = sizes();
    s.selectTemplate('notched');
    s.setParam('d', 44);
    s.sweep = typed;
    s.frac = { mode: 'manual', eps: 0.3 };
    s.job = job('bitti', 'notched');
    return s;
  };
  const state = (s: AppState, key = 'notched') => [s.bases[key].d, s.origins[key]?.d, s.sweeps[key], s.frac];
  const mine = [44, 'elle', typed, { mode: 'manual', eps: 0.3 }];

  it('comes back with Son çözüme dön', async () => {
    const s = work();
    await open(s, 'notched', old(7));
    expect(state(s)).toEqual([7, 'run', {}, { mode: 'manual', eps: 0.9 }]);
    await back(s, job('bitti', 'notched'));
    expect(state(s)).toEqual(mine);
    expect([s.view, s.templateKey]).toEqual(['result', 'notched']);
  });
  it('two old runs in a row, of the same or of another specimen: the first typed values stay', async () => {
    const s = work();
    s.selectTemplate('tensile');
    s.setParam('d', 55);
    await open(s, 'notched', old(7));
    await open(s, 'notched', old(8, {}, 0.8));
    await open(s, 'tensile', old(9, {}, 0.7));
    await back(s, job('bitti', 'notched'));
    expect(state(s)).toEqual(mine);
    expect([s.bases.tensile.d, s.origins.tensile?.d]).toEqual([55, 'elle']);
  });
  it('a new solve after an old run: the older values are dropped', async () => {
    const s = work();
    await open(s, 'plate', old(7));
    await solve(s, job('bitti'));
    await open(s, 'plate', old(8));
    await back(s, job('bitti'));
    expect(state(s, 'plate').slice(0, 3)).toEqual([7, 'run', {}]);
  });
  it('a solve that did not start drops nothing', async () => {
    const s = work();
    await open(s, 'plate', old(7));
    m(api.startRun).mockRejectedValue(new Error('x'));
    await s.runStudy();
    await back(s, job('bitti', 'notched'));
    expect(state(s, 'plate')[0]).toBe(10);
  });
  it('nothing solved yet: back to the specimen and the values that were typed', async () => {
    const s = work();
    s.job = { ...job('boşta'), template: null };
    expect(s.backToTyped).toBe(false);
    await open(s, 'flat', old(7));
    expect(s.backToTyped).toBe(true);
    await open(s, 'plate', old(7));
    await back(s, { ...job('boşta'), template: null });
    expect([s.view, s.templateKey, s.backToTyped]).toEqual(['sizes', 'notched', false]);
    expect(state(s)).toEqual(mine);
    expect([s.bases.flat.d, s.bases.plate.d]).toEqual([10, 10]);
  });
  it('also from the sizes of the old run', async () => {
    const s = work();
    s.job = { ...job('boşta'), template: null };
    await open(s, 'plate', old(7));
    s.show('sizes');
    await back(s, { ...job('boşta'), template: null });
    expect([s.view, s.templateKey]).toEqual(['sizes', 'notched']);
  });
  it('a material that came meanwhile fills the kept boxes too', async () => {
    const s = work();
    s.applyFills({ tensile: { d: 20 } }, {});
    await open(s, 'tensile', old(7));
    s.applyFills({ tensile: { d: 21 } }, {});
    await back(s, job('bitti', 'notched'));
    expect([s.bases.tensile.d, s.origins.tensile?.d]).toEqual([21, 'test']);
  });
  it('a size, a sweep and a crack limit changed after opening stay; the untouched boxes come back', async () => {
    const s = work();
    s.templates = ALL.map((x) => ({ ...x, params: [...x.params, { ...x.params[0], name: 'r' }] }));
    s.setParam('r', 5);
    const both = { ...old(7), base: { d: 7, r: 3 } };
    await open(s, 'notched', both);
    s.setParam('d', 60);
    await back(s, job('bitti', 'notched'));
    expect([s.base, s.origins.notched, s.sweep, s.frac.eps]).toEqual([{ d: 60, r: 5 }, { d: 'elle', r: 'elle' }, typed, 0.3]);
    await open(s, 'notched', both);
    s.sweep = { r: [1, 2, 2] };
    s.frac = { mode: 'manual', eps: 0.5 };
    await back(s, job('bitti', 'notched'));
    expect([s.base, s.sweep, s.frac.eps]).toEqual([{ d: 60, r: 5 }, { r: [1, 2, 2] }, 0.5]);
  });
  it('a crack limit set on another specimen stays too', async () => {
    const s = work();
    await open(s, 'tensile', old(7));
    s.selectTemplate('notched');
    s.frac = { mode: 'manual', eps: 0.5 };
    await back(s, job('bitti', 'notched'));
    expect(state(s)).toEqual([44, 'elle', typed, { mode: 'manual', eps: 0.5 }]);
  });
  it('an edit between two old runs becomes what is kept; the rest keeps the first values', async () => {
    const s = work();
    await open(s, 'notched', old(7));
    s.setParam('d', 60);
    s.frac = { mode: 'manual', eps: 0.5 };
    await open(s, 'notched', old(8, { d: [4, 5, 2] }, 0.8));
    await back(s, job('bitti', 'notched'));
    expect(state(s)).toEqual([60, 'elle', typed, { mode: 'manual', eps: 0.5 }]);
    await open(s, 'notched', old(7));
    s.sweep = { d: [6, 7, 2] };
    await open(s, 'notched', old(8));
    await back(s, job('bitti', 'notched'));
    expect(state(s)).toEqual([60, 'elle', { d: [6, 7, 2] }, { mode: 'manual', eps: 0.5 }]);
  });
  it('a typed size survives a material that came while the old run was open', async () => {
    const s = work();
    s.setParam('d', 45);
    await open(s, 'notched', old(7));
    s.applyFills({ notched: { d: 21 } }, {});
    await back(s, job('bitti', 'notched'));
    expect(state(s).slice(0, 2)).toEqual([45, 'elle']);
  });
  it('the server has no old run any more: the values come back, the card goes and it is said', async () => {
    const s = work();
    await open(s, 'plate', old(7));
    m(api.backRun).mockRejectedValue(new api.ApiError('Açık eski bir çalışma yok.', 'history', 400));
    m(api.runStatus).mockResolvedValue({ ...job('boşta'), template: null });
    await s.backToLatest();
    expect([s.bases.plate.d, s.frac.eps, s.job?.old, s.view, s.backToTyped]).toEqual([10, 0.3, undefined, 'sizes', false]);
    expect(s.error).toEqual({ message: 'Açık eski bir çalışma yok.', field: 'run' });
  });
  it('refused because another tab solves: its run is followed', async () => {
    const s = work();
    await open(s, 'notched', old(7));
    m(api.backRun).mockRejectedValue(new api.ApiError('Zaten bir çözüm sürüyor.', 'history', 409));
    m(api.runStatus).mockResolvedValue(job('çözülüyor', 'notched'));
    await s.backToLatest();
    expect([...state(s).slice(0, 2), s.busy, s.view]).toEqual([44, 'elle', true, 'sizes']);
    m(api.runStatus).mockResolvedValue(job('bitti', 'notched'));
    await vi.advanceTimersByTimeAsync(POLL_MS);
    expect(s.busy).toBe(false);
  });
  it.each(['back', 'status'])('no answer (%s): everything stays, and it can be tried again', async (which) => {
    const s = work();
    await open(s, 'notched', old(7));
    m(api.backRun).mockRejectedValue(which === 'back' ? new api.ApiError('Sunucuya ulaşılamadı.') : new api.ApiError('x', 'history', 400));
    m(api.runStatus).mockRejectedValue(new api.ApiError('Sunucuya ulaşılamadı.'));
    await s.backToLatest();
    expect([s.bases.notched.d, s.job?.old, s.view, s.error]).toEqual([7, 'x', 'result', { message: 'Sunucuya ulaşılamadı.', field: 'run' }]);
    await back(s, job('bitti', 'notched'));
    expect(state(s)).toEqual(mine);
    expect(s.error).toBeNull();
  });
  it('a solve of another specimen ends the old run: what was typed comes back, also the crack limit a plate does not use', async () => {
    const s = work();
    s.selectTemplate('plate');
    s.setParam('d', 17);
    await open(s, 'plate', old(8));
    await open(s, 'notched', old(7));
    s.selectTemplate('plate');
    s.setParam('d', 33);
    await solve(s, job('bitti'));
    expect(state(s)).toEqual(mine); // notched and the limit
    expect(s.bases.plate.d).toBe(33);
    const n = work();
    n.material = { id: 'm', digest: 'm' } as api.MaterialInfo;
    n.selectTemplate('plate');
    n.setParam('d', 17);
    await open(n, 'plate', old(8));
    n.selectTemplate('notched');
    await solve(n, job('bitti', 'notched'));
    expect([n.bases.plate.d, n.origins.plate?.d]).toEqual([17, 'elle']);
  });
  it('a solve with the crack limit off: it stays off, and the typed number is back in its box', async () => {
    const off = { base: { d: 7 }, sweep: {}, fracture: null, material: null };
    const run = async (edit?: AppState['frac']) => {
      const s = work();
      s.material = { id: 'm', digest: 'm' } as api.MaterialInfo;
      await open(s, 'notched', off);
      expect(s.frac).toEqual({ mode: 'off', eps: null });
      if (edit) s.frac = edit;
      s.selectTemplate('tensile');
      await solve(s, { ...job('bitti', 'tensile'), inputs: { base: { ...s.base }, sweep: {}, fracture: null, material: 'm' } });
      return s;
    };
    const s = await run();
    expect(s.frac).toEqual({ mode: 'off', eps: 0.3 });
    expect([s.inputsMatch, s.bases.notched.d]).toEqual([true, 44]); // the new result is not outdated by it
    expect((await run({ mode: 'off', eps: 0.5 })).frac).toEqual({ mode: 'off', eps: 0.5 }); // typed since
  });
  it('Son çözüme dön pressed twice asks once', async () => {
    const s = work();
    await open(s, 'notched', old(7));
    m(api.backRun).mockResolvedValueOnce(job('bitti', 'notched')).mockRejectedValue(new api.ApiError('Açık eski bir çalışma yok.', 'history', 400));
    await Promise.all([s.backToLatest(), s.backToLatest()]);
    expect(api.backRun).toHaveBeenCalledTimes(1);
    expect([s.error, ...state(s)]).toEqual([null, ...mine]);
    await s.backToLatest(); // a later press is heard again
    expect(api.backRun).toHaveBeenCalledTimes(2);
  });
  it('the run that is returned to is not compared with itself; another one stays', async () => {
    for (const [folder, left] of [['latest', undefined], ['z', 'z']] as const) {
      const s = work();
      await open(s, 'notched', old(7));
      s.overlay = { template: 'notched', label: 'x', folder, curves: [{ name: 'a', points: [[0, 1]] }] };
      await back(s, { ...job('bitti', 'notched'), folder: 'latest' });
      expect(s.overlay?.folder).toBe(left);
    }
  });
  it('a solve that used the crack limit keeps it', async () => {
    const s = work();
    s.material = { id: 'm', digest: 'm' } as api.MaterialInfo;
    await open(s, 'notched', old(7));
    await solve(s, job('bitti', 'notched'));
    expect(state(s)).toEqual([7, 'run', {}, { mode: 'manual', eps: 0.9 }]);
  });
  it('a crack setting that the old run did not bring stays as it is', async () => {
    const s = work();
    await open(s, 'notched');
    s.frac = { mode: 'off', eps: null };
    await back(s, job('bitti', 'notched'));
    expect(s.frac.mode).toBe('off');
  });
});

describe('typed again as the old run has it', () => {
  const inputs = { base: { d: 7 }, sweep: { d: [4, 5, 2] as [number, number, number] }, fracture: { mode: 'manual', eps_f: 0.9 }, material: null };
  const after = async (edit: (s: AppState) => void) => {
    const s = sizes();
    s.selectTemplate('notched');
    s.setParam('d', 44);
    s.sweep = { d: [1, 2, 3] };
    s.frac = { mode: 'manual', eps: 0.3 };
    m(api.openRun).mockResolvedValue({ ...job('bitti', 'notched'), old: 'x', inputs });
    await s.openRun({ template: 'notched', folder: 'x' } as api.RunInfo);
    edit(s);
    m(api.backRun).mockResolvedValue(job('bitti', 'notched'));
    await s.backToLatest();
    return [s.base.d, s.sweep.d, s.frac.eps];
  };
  it('it is the user\'s own value and stays', async () => {
    expect(await after((s) => { s.setParam('d', 60); s.setParam('d', 7); })).toEqual([7, [1, 2, 3], 0.3]);
    expect(await after((s) => { s.setSweep('d', 0, 3); s.setSweep('d', 0, 4); })).toEqual([44, [4, 5, 2], 0.3]);
    expect(await after((s) => { s.frac = { mode: 'manual', eps: 0.5 }; s.frac = { mode: 'manual', eps: 0.9 }; })).toEqual([44, [1, 2, 3], 0.9]);
  });
  it('a limit only switched off and on again is no edit', async () => {
    expect(await after((s) => { s.frac = { mode: 'off', eps: 0.9 }; s.frac = { mode: 'manual', eps: 0.9 }; })).toEqual([44, [1, 2, 3], 0.3]);
  });
});

describe('two answers in the wrong order', () => {
  const later = () => { let ok!: (v: api.JobStatus) => void; const p = new Promise<api.JobStatus>((r) => { ok = r; }); return { p, ok }; };
  const old = (key: api.TemplateKey, d: number) => ({ ...job('bitti', key), old: key, folder: key,
    inputs: { base: { d }, sweep: {}, fracture: null, material: null } }) as api.JobStatus;
  const run = (template: api.TemplateKey) => ({ template, folder: template }) as api.RunInfo;
  it('the run opened last is the one on screen, and the server is asked for it last', async () => {
    const s = sizes(), a = later();
    m(api.openRun).mockReturnValueOnce(a.p).mockResolvedValueOnce(old('flat', 8));
    const first = s.openRun(run('notched')), second = s.openRun(run('flat'));
    await vi.advanceTimersByTimeAsync(0);
    expect(api.openRun).toHaveBeenCalledTimes(1); // one at a time: the server ends with the last one too
    a.ok(old('notched', 7));
    expect(await Promise.all([first, second])).toEqual([false, true]);
    expect([s.job?.folder, s.templateKey, s.base.d, s.bases.notched?.d]).toEqual(['flat', 'flat', 8, undefined]);
  });
  it('a solve or the way back pressed after it wins', async () => {
    const s = sizes(), a = later();
    s.setParam('d', 33);
    m(api.openRun).mockReturnValueOnce(a.p);
    m(api.startRun).mockResolvedValue(job('çözülüyor'));
    const open = s.openRun(run('notched')), solving = s.runStudy();
    a.ok(old('notched', 7));
    await Promise.all([open, solving]);
    expect([await open, s.job?.state, s.templateKey, s.base.d]).toEqual([false, 'çözülüyor', 'plate', 33]);
    const n = sizes(), b = later();
    n.job = { ...old('plate', 9) };
    m(api.openRun).mockReturnValueOnce(b.p);
    m(api.backRun).mockResolvedValue({ ...job('bitti'), folder: 'latest' });
    const again = n.openRun(run('notched')), back = n.backToLatest();
    b.ok(old('notched', 7));
    await Promise.all([again, back]);
    expect([n.job?.folder, n.templateKey]).toEqual(['latest', 'plate']);
  });
});

describe('a reload while an old run is open', () => {
  const typed = { d: [1, 2, 3] as [number, number, number] };
  const inputs = { base: { d: 7 }, sweep: {}, fracture: { mode: 'manual', eps_f: 0.9 }, material: null };
  const old = (over: Partial<api.JobStatus> = {}): api.JobStatus => ({ ...job('bitti', 'notched'), old: 'x', folder: 'x', inputs, ...over });
  const store = () => {
    const m = new Map<string, string>();
    return { m, getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => { m.set(k, v); }, removeItem: (k: string) => { m.delete(k); } };
  };
  /** typed on the notched and on the plate, then an old notched run is opened */
  const before = async (kv: ReturnType<typeof store>, solved = true) => {
    const s = new AppState(kv);
    await s.init();
    s.step = 'sim';
    s.setParam('d', 17);
    s.selectTemplate('notched');
    s.setParam('d', 44);
    s.sweep = typed;
    s.frac = { mode: 'manual', eps: 0.3 };
    if (solved) s.job = job('bitti', 'notched');
    m(api.openRun).mockResolvedValue(old());
    await s.openRun({ template: 'notched', folder: 'x' } as api.RunInfo);
    return s;
  };
  /** the page is loaded again; the server says `now` */
  const again = async (kv: ReturnType<typeof store> | null, now: api.JobStatus) => {
    m(api.runStatus).mockResolvedValue(now);
    const s = new AppState(kv);
    await s.init();
    return s;
  };
  const values = (s: AppState) => [s.bases.notched?.d, s.origins.notched?.d, s.sweeps.notched ?? {}, s.frac, s.bases.plate?.d];

  it('the boxes are as they were, and the way back brings what was typed', async () => {
    const kv = store();
    const s = await before(kv);
    s.selectTemplate('plate');
    s.setParam('d', 18); // changed while the old run is open
    s.saveTyped();
    const n = await again(kv, old());
    expect(values(n)).toEqual([7, 'run', {}, { mode: 'manual', eps: 0.9 }, 18]);
    expect([n.view, n.templateKey, n.backToTyped, n.inputsMatch]).toEqual(['result', 'notched', false, true]);
    m(api.backRun).mockResolvedValue(job('bitti', 'notched'));
    await n.backToLatest();
    expect(values(n)).toEqual([44, 'elle', typed, { mode: 'manual', eps: 0.3 }, 18]);
    n.saveTyped(); // the old run is gone; what was typed is kept in the ordinary way
    expect(values(await again(kv, job('bitti', 'notched')))).toEqual([44, 'elle', typed, { mode: 'manual', eps: 0.3 }, 18]);
  });
  it('nothing was solved before: the way back is still to the typed values', async () => {
    const kv = store();
    (await before(kv, false)).saveTyped();
    const n = await again(kv, old());
    expect(n.backToTyped).toBe(true);
  });
  it('values of a test come from the material there is after the reload', async () => {
    const kv = store();
    const s = await before(kv);
    s.applyFills({ tensile: { d: 20 }, plate: { d: 99 } }, {}, ['plate', 'tensile', 'flat']);
    s.saveTyped();
    const gone = await again(kv, old());
    expect([gone.bases.tensile.d, gone.origins.tensile?.d, gone.bases.plate.d]).toEqual([10, undefined, 17]);
    s.saveTyped();
    const fast = new AppState(kv);
    fast.material = { id: 'm', fills: { tensile: { d: 21 } }, missing: {} } as unknown as api.MaterialInfo; // it was first
    await fast.init();
    expect([fast.bases.tensile.d, fast.origins.tensile?.d]).toEqual([21, 'test']);
  });
  describe('with a test in Malzeme', () => {
    const had = { file: malzeme.file, result: malzeme.result, E: malzeme.inputs.E_fixed };
    afterEach(() => { malzeme.file = had.file; malzeme.result = had.result; malzeme.inputs.E_fixed = had.E; });
    /** Malzeme has its answer; the server's gives these sizes */
    const fit = async (s: AppState, E: number, d: number) => {
      malzeme.inputs.E_fixed = E;
      m(api.fitMaterial).mockResolvedValue({ id: `m${E}`, fills: { tensile: { d }, plate: { d } }, missing: {} });
      expect(await s.useFitMaterial()).toBe(true);
    };
    const boxes = (s: AppState) => (['tensile', 'plate'] as const).map((k) => [s.bases[k].d, s.origins[k]?.d]);
    /** a test with d = 20 is loaded and an old run with d = 7 is opened, then the page is loaded again */
    const reloaded = async (key: 'tensile' | 'plate') => {
      malzeme.file = { file_id: 'f1', name: 't.csv', rows: 3, columns: ['e', 's'], guess: [0, 1], guess_x2: null,
        mode_guess: 'stress_strain', is_sample: false, defaults: { A0: null, L0: null } };
      malzeme.result = { results: {} } as any;
      const kv = store(), run = { ...old(), template: key };
      const s = new AppState(kv);
      await s.init();
      await fit(s, 200, 20);
      m(api.openRun).mockResolvedValue(run);
      await s.openRun({ template: key, folder: 'x' } as api.RunInfo);
      const shown = boxes(s);
      s.saveTyped();
      return { kv, run, shown, n: await again(kv, run) };
    };

    it.each(['tensile', 'plate'] as const)('the %s keeps the sizes of the run when the same material is sent again', async (key) => {
      const { shown, n } = await reloaded(key);
      expect(shown).toContainEqual([7, 'run']);
      await fit(n, 200, 20);
      expect(boxes(n)).toEqual(shown);
      m(api.backRun).mockResolvedValue(job('bitti', key));
      await n.backToLatest();
      expect(boxes(n)).toEqual([[20, 'test'], [20, 'malzeme']]);
    });
    it('also when the page is loaded twice before the material is back', async () => {
      const { kv, run, shown, n } = await reloaded('tensile');
      n.saveTyped();
      const twice = await again(kv, run);
      await fit(twice, 200, 20);
      expect(boxes(twice)).toEqual(shown);
    });
    it('a later change in Malzeme fills them as always', async () => {
      const { n } = await reloaded('tensile');
      await fit(n, 200, 20);
      await fit(n, 210, 20);
      expect(boxes(n)[0]).toEqual([20, 'test']);
    });
    it('so does another test that is there after the reload', async () => {
      const { n } = await reloaded('tensile');
      await fit(n, 200, 21);
      expect(boxes(n)[0]).toEqual([21, 'test']);
    });
  });
  it.each([
    ['the server shows no old run any more', { old: null }],
    ['it shows another one', { folder: 'y' }],
  ])('dropped when %s', async (_, over) => {
    const kv = store();
    (await before(kv)).saveTyped();
    const n = await again(kv, old(over));
    expect([n.bases.notched.d, n.frac.mode, kv.m.size, n.started]).toEqual([10, 'off', 0, true]);
  });
  it('kept while the server gives no answer', async () => {
    const kv = store();
    (await before(kv)).saveTyped();
    m(api.runStatus).mockRejectedValue(new Error('x'));
    const n = new AppState(kv);
    await n.init();
    n.saveTyped();
    expect([n.started, kv.m.size]).toEqual([true, 1]);
  });
  it('a store that is broken, foreign or blocked never stops the start', async () => {
    const kv = store();
    (await before(kv)).saveTyped();
    const [key, good] = [...kv.m][0], g = JSON.parse(good);
    const bad = ['', '{', 'null', '7', '[]', '{}', JSON.stringify({ ...g, run: { ...g.run, typed: null } }), JSON.stringify({ ...g, run: undefined }), JSON.stringify({ ...g, bases: { notched: { d: 'x' } } }),
      JSON.stringify({ ...g, bases: { ...g.bases, notched: {} } }), JSON.stringify({ ...g, frac: 3 }), JSON.stringify({ ...g, sweeps: { notched: { d: [1] } } }),
      JSON.stringify({ ...g, run: { ...g.run, typed: { ...g.run.typed, boxes: { notched: { base: { d: 1 } } } } } }), JSON.stringify({ ...g, run: { ...g.run, typed: { ...g.run.typed, key: 'x' } } })];
    for (const text of bad) {
      kv.m.set(key, text);
      const n = await again(kv, old());
      expect([n.started, n.view, n.bases.notched.d, n.frac.mode, n.error], text).toEqual([true, 'result', 10, 'off', null]);
    }
    const no = () => { throw new Error('blocked'); };
    const n = await again({ m: new Map(), getItem: no, setItem: no, removeItem: no }, old());
    n.saveTyped();
    expect(n.started).toBe(true);
    expect((await again(null, old())).started).toBe(true);
  });
});

describe('a reload in the ordinary state', () => {
  const typed = { d: [1, 2, 3] as [number, number, number] };
  const store = () => {
    const m = new Map<string, string>();
    return { m, getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => { m.set(k, v); }, removeItem: (k: string) => { m.delete(k); } };
  };
  const start = async (kv: ReturnType<typeof store>, now: api.JobStatus = { ...job('boşta'), template: null }) => {
    m(api.runStatus).mockResolvedValue(now);
    const s = new AppState(kv);
    await s.init();
    return s;
  };
  const type = (s: AppState) => {
    s.setParam('d', 17);
    s.selectTemplate('notched');
    s.setParam('d', 44);
    s.sweep = typed;
    s.frac = { mode: 'manual', eps: 0.3 };
  };
  const values = (s: AppState) => [s.bases.plate?.d, s.origins.plate?.d, s.bases.notched?.d, s.sweeps.notched, s.frac];
  const mine = [17, 'elle', 44, typed, { mode: 'manual', eps: 0.3 }];

  it.each(['boşta', 'bitti', 'hata'] as const)('what was typed is there again (%s)', async (state) => {
    const kv = store(), s = await start(kv);
    type(s);
    s.saveTyped();
    const n = await start(kv, state === 'boşta' ? undefined : job(state, 'notched'));
    expect(values(n)).toEqual(mine);
    expect(n.backToTyped).toBe(false);
    n.saveTyped();
    expect(values(await start(kv))).toEqual(mine);
  });
  it('the result that was solved with the typed sizes still belongs to them', async () => {
    const kv = store(), s = await start(kv);
    s.setParam('d', 17);
    s.saveTyped();
    const n = await start(kv, { ...job('bitti'), inputs: { base: { d: 17 }, sweep: {}, fracture: null, material: null } });
    expect([n.view, n.inputsMatch, n.outdated]).toEqual(['result', true, false]);
  });
  it('nothing typed: nothing is kept', async () => {
    const kv = store(), s = await start(kv);
    s.applyFills({ tensile: { d: 20 } }, {});
    s.saveTyped();
    expect(kv.m.size).toBe(0);
  });
  it('only a limit or only a sweep is enough', async () => {
    for (const edit of [(s: AppState) => { s.frac = { mode: 'off', eps: 0.4 }; }, (s: AppState) => { s.sweep = typed; }]) {
      const kv = store(), s = await start(kv);
      edit(s);
      s.saveTyped();
      const n = await start(kv);
      expect([n.frac, n.sweeps]).toEqual([s.frac, s.sweeps]);
      expect(kv.m.size).toBe(1);
    }
  });
  it('the sizes of a test come from the test, not from what was kept', async () => {
    const kv = store(), s = await start(kv);
    s.applyFills({ tensile: { d: 20 } }, {});
    s.setParam('d', 17);
    s.saveTyped();
    const n = await start(kv);
    expect([n.bases.tensile?.d, n.origins.tensile?.d, n.bases.plate.d]).toEqual([10, undefined, 17]);
  });
  it('an old run opened meanwhile by another tab leaves them alone', async () => {
    const kv = store(), s = await start(kv);
    type(s);
    s.saveTyped();
    expect(values(await start(kv, { ...job('bitti', 'notched'), old: 'x', folder: 'x' }))).toEqual(mine);
  });
  it('the server did not give the boxes: what was kept stays kept', async () => {
    const kv = store(), s = await start(kv);
    type(s);
    s.saveTyped();
    m(api.templates).mockRejectedValueOnce(new Error('x'));
    (await start(kv)).saveTyped();
    expect(values(await start(kv))).toEqual(mine);
  });
});

describe('the list of runs', () => {
  const run = { template: 'plate', folder: 'x' } as api.RunInfo;
  const opened = async () => {
    const s = sizes();
    m(api.listRuns).mockResolvedValue([run]);
    await s.openHistory();
    return s;
  };
  it('closes when a run is opened, and stays when it cannot be', async () => {
    const s = await opened();
    expect([s.historyOpen, s.runs]).toEqual([true, [run]]);
    m(api.openRun).mockRejectedValue(new api.ApiError('Zaten bir çözüm sürüyor.', 'history', 409));
    await s.openRun(run);
    expect([s.historyOpen, s.historyError]).toEqual([true, 'Zaten bir çözüm sürüyor.']);
    m(api.openRun).mockResolvedValue(job('bitti'));
    await s.openRun(run);
    expect([s.historyOpen, s.historyError, s.view]).toEqual([false, null, 'result']);
  });
  it('stays while comparing, also from the specimens; the same button takes the curve away', async () => {
    const s = await opened();
    s.show('pick');
    m(api.runCurves).mockResolvedValue({ template: 'plate', label: 'x', curves: [{ name: 'a', points: [[0, 1]] }] });
    await s.compareRun(run);
    expect([s.historyOpen, s.overlay?.folder, s.view]).toEqual([true, 'x', 'result']);
    await s.compareRun(run);
    expect([s.historyOpen, s.overlay]).toEqual([true, null]);
  });
  const curves = (label: string): api.RunCurves => ({ template: 'plate', label, curves: [{ name: 'a', points: [[0, 1]] }] });
  /** answers that come when they are told to */
  const held = (f: unknown) => {
    const waiting: { ok: (v: unknown) => void; no: (e: unknown) => void }[] = [];
    m(f).mockImplementation(() => new Promise((ok, no) => waiting.push({ ok, no })));
    return waiting;
  };
  const other = { template: 'plate', folder: 'y' } as api.RunInfo;
  it('Karşılaştır pressed twice before the answer asks once and shows the curve', async () => {
    const s = await opened(), answers = held(api.runCurves);
    const all = [s.compareRun(run), s.compareRun(run)];
    expect(answers).toHaveLength(1);
    answers[0].ok(curves('x'));
    await Promise.all(all);
    expect(s.overlay?.folder).toBe('x');
  });
  it('the run pressed last is compared, whichever answer comes first', async () => {
    const s = await opened(), answers = held(api.runCurves);
    const all = [s.compareRun(run), s.compareRun(other)];
    answers[1].ok(curves('y'));
    answers[0].ok(curves('x'));
    await Promise.all(all);
    expect(s.overlay?.folder).toBe('y');
    const late = s.compareRun(run); // then back to the one that is still shown
    await s.compareRun(other);
    answers[2].ok(curves('x'));
    await late;
    expect(s.overlay?.folder).toBe('y');
  });
  it('taking the curve away leads back to where the comparison began', async () => {
    const s = await opened();
    m(api.runCurves).mockResolvedValue(curves('x'));
    for (const view of ['pick', 'sizes'] as const) {
      s.show(view);
      await s.compareRun(run);
      expect(s.view).toBe('result');
      await s.compareRun(run);
      expect(s.view).toBe(view);
    }
  });
  it('closed while a run is being opened: a failure is said on the screen, success is reported', async () => {
    const s = await opened();
    for (const [view, field] of [['sizes', 'run'], ['pick', 'genel']] as const) {
      s.show(view);
      const answers = held(api.openRun), opening = s.openRun(run);
      s.closeHistory();
      answers[0].no(new api.ApiError('Dosya yok.', 'history', 409));
      expect(await opening).toBe(false);
      expect(s.error).toEqual({ message: 'Dosya yok.', field });
    }
    m(api.openRun).mockResolvedValue(job('bitti'));
    expect(await s.openRun(run)).toBe(true);
    expect(s.error).toBeNull();
  });
  it('opening the compared run ends the comparison, also one on its way', async () => {
    const s = await opened();
    m(api.runCurves).mockResolvedValue(curves('x'));
    await s.compareRun(run);
    m(api.openRun).mockResolvedValue(job('bitti'));
    await s.openRun(run);
    expect(s.overlay).toBeNull();
    const answers = held(api.runCurves), late = s.compareRun(run);
    await s.openRun(run);
    answers[0].ok(curves('x'));
    await late;
    expect(s.overlay).toBeNull();
  });
  it('closes on the way to the result and to Malzeme; Escape closes it before anything else', async () => {
    const s = await opened();
    s.job = job('bitti');
    s.showResult();
    expect([s.historyOpen, s.view]).toEqual([false, 'result']);
    await s.openHistory();
    expect([s.back(), s.historyOpen, s.view]).toEqual([true, false, 'result']);
    await s.openHistory();
    s.setStep('mat');
    expect(s.historyOpen).toBe(false);
  });
  it('is not called empty before the server has answered, and says why there is none', async () => {
    const s = sizes();
    m(api.listRuns).mockRejectedValue(new api.ApiError('Sunucu hatası (500).'));
    await s.openHistory();
    expect([s.listed, s.historyError]).toEqual([false, 'Sunucu hatası (500).']);
    s.closeHistory();
    m(api.listRuns).mockResolvedValue([]);
    await s.openHistory();
    expect([s.listed, s.historyError]).toEqual([true, null]);
  });
});

describe('the result is never empty', () => {
  it('an old run without cases: the sizes, and it is said', async () => {
    const s = sizes();
    m(api.openRun).mockResolvedValue(job('bitti', 'notched', []));
    await s.openRun({ template: 'notched', folder: 'x' } as api.RunInfo);
    expect([s.view, s.templateKey, s.error?.field]).toEqual(['sizes', 'notched', 'run']);
  });
  const back = async (latest: api.JobStatus) => {
    const s = sizes();
    s.job = job('bitti');
    s.show('result');
    m(api.backRun).mockResolvedValue(latest);
    await s.backToLatest();
    return [s.view, s.templateKey];
  };
  it('Son çözüme dön: the same specimen stays on the result', async () => {
    expect(await back(job('bitti'))).toEqual(['result', 'plate']);
  });
  it('to the result of another specimen', async () => {
    expect(await back(job('bitti', 'flat'))).toEqual(['result', 'flat']);
  });
  it('to the sizes when there was no run, or it brought nothing', async () => {
    expect(await back({ ...job('boşta'), template: null })).toEqual(['sizes', 'plate']);
    expect(await back(job('hata', 'notched'))).toEqual(['sizes', 'notched']);
  });
  it('on the sizes it only changes the run', async () => {
    const s = sizes();
    m(api.backRun).mockResolvedValue(job('bitti', 'flat'));
    await s.backToLatest();
    expect([s.view, s.templateKey]).toEqual(['sizes', 'plate']);
  });
  it('Sonucu göster leads to the run of its own specimen', () => {
    const s = sizes();
    s.job = job('bitti', 'flat');
    s.showResult();
    expect([s.view, s.templateKey, s.tensileKey]).toEqual(['result', 'flat', 'flat']);
  });
});

describe('Sonuç › only while the inputs are the solved ones', () => {
  const inputs = (over = {}) => ({ base: { d: 10 }, sweep: {}, fracture: null, material: null, ...over });
  const plate = (over = {}) => { const s = sizes(); s.job = { ...job('bitti'), inputs: inputs(over) }; return s; };
  const notched = (over = {}, curves: api.TestCurve[] = []) => {
    const s = sizes();
    s.selectTemplate('notched');
    s.material = { id: 'x', digest: 'm1' } as api.MaterialInfo;
    s.job = { ...job('bitti', 'notched'), inputs: inputs({ material: 'm1', ...over }), test_curves: curves };
    return s;
  };
  it('a size changed and changed back', () => {
    const s = plate();
    expect(s.inputsMatch).toBe(true);
    s.setParam('d', 11);
    expect(s.inputsMatch).toBe(false);
    s.setParam('d', 10);
    expect(s.inputsMatch).toBe(true);
  });
  it('the whole sweep counts', () => {
    const s = plate({ sweep: { d: [5, 15, 3] } });
    expect(s.inputsMatch).toBe(false);
    s.sweep = { d: [5, 15, 3] };
    expect(s.inputsMatch).toBe(true);
    s.sweep = { d: [5, 15, 4] };
    expect(s.inputsMatch).toBe(false);
  });
  it('the material counts, except for the plate', () => {
    const s = notched();
    expect(s.inputsMatch).toBe(true);
    s.material = { id: 'x', digest: 'm2' } as api.MaterialInfo;
    expect(s.inputsMatch).toBe(false);
    const p = plate();
    p.material = { id: 'x', digest: 'm2' } as api.MaterialInfo;
    expect(p.inputsMatch).toBe(true);
  });
  it('Çatlak başlangıcı and the comparison tests count', () => {
    const s = notched({ fracture: { mode: 'manual', eps_f: 0.5 } });
    expect(s.inputsMatch).toBe(false);
    s.frac = { mode: 'manual', eps: 0.5 };
    expect(s.inputsMatch).toBe(true);
    s.frac = { mode: 'manual', eps: 0.6 };
    expect(s.inputsMatch).toBe(false);
    const curve = { name: 'a', points: [[0, 1]] as [number, number][] };
    const c = notched({}, [curve]);
    expect(c.inputsMatch).toBe(false);
    c.cmpCurves = [curve];
    expect(c.inputsMatch).toBe(true);
  });
  it('another specimen or a run without cases: no', () => {
    const s = plate();
    s.selectTemplate('notched');
    expect(s.inputsMatch).toBe(false);
    const empty = plate();
    empty.job = { ...empty.job!, rows: [] };
    expect(empty.inputsMatch).toBe(false);
  });
  it('an old run: only the plate can be compared, its material is in its sizes', () => {
    const s = sizes();
    s.job = job('bitti');
    s.setParam('d', 7);
    expect(s.inputsMatch).toBe(true);
    s.setParam('d', 8);
    expect(s.inputsMatch).toBe(false);
    const n = notched();
    delete n.job!.inputs;
    n.setParam('d', 7);
    expect(n.inputsMatch).toBe(false);
  });
});

describe('a result of other sizes or another material says so', () => {
  const mat = (digest: string) => ({ id: digest, digest }) as api.MaterialInfo;
  const inputs = (over = {}) => ({ base: { d: 10 }, sweep: {}, fracture: null, material: 'm1', ...over });
  const solved = (over: Partial<api.JobStatus> = {}, key: api.TemplateKey = 'notched') => {
    const s = sizes();
    s.selectTemplate(key);
    s.material = mat('m1');
    s.job = { ...job('bitti', key), inputs: inputs(), ...over };
    return s;
  };
  const open = async (s: AppState, status: Partial<api.JobStatus>, key: api.TemplateKey = 'notched') => {
    m(api.openRun).mockResolvedValue({ ...job('bitti', key), old: 'x', folder: 'x', ...status });
    await s.openRun({ template: key, folder: 'x' } as api.RunInfo);
  };
  it('sizes and sweep: changed, and changed back', () => {
    const s = solved();
    expect(s.outdated).toBe(false);
    s.setParam('d', 11);
    expect(s.outdated).toBe(true);
    s.setParam('d', 10);
    expect(s.outdated).toBe(false);
    s.sweep = { d: [1, 2, 3] };
    expect(s.outdated).toBe(true);
  });
  it('the material, except for the plate; none at the moment is no other one', () => {
    const s = solved(), p = solved({}, 'plate');
    s.material = p.material = mat('m2');
    expect([s.outdated, p.outdated]).toEqual([true, false]);
    s.material = null;
    expect(s.outdated).toBe(false);
  });
  it('the crack limit and the comparison tests are neither', () => {
    const s = solved();
    s.frac = { mode: 'manual', eps: 0.5 };
    s.cmpCurves = [{ name: 'a', points: [[0, 1]] }];
    expect(s.outdated).toBe(false);
  });
  it('an opened run: not because it had another material, only after a change', async () => {
    const s = solved();
    await open(s, { inputs: inputs({ base: { d: 7 }, material: 'm0' }) });
    expect(s.outdated).toBe(false);
    s.material = mat('m2');
    expect(s.outdated).toBe(true);
    s.material = mat('m1');
    expect(s.outdated).toBe(false);
    s.setParam('d', 8);
    expect(s.outdated).toBe(true);
  });
  it('an opened run takes the material it had: it belongs to it', async () => {
    const s = solved();
    await open(s, { inputs: inputs({ material: 'm0' }) });
    s.material = mat('m0');
    expect(s.outdated).toBe(false);
  });
  it('an opened run while the material is only on its way: no claim', async () => {
    const s = solved();
    s.material = null;
    const had = malzeme.file;
    malzeme.file = { file_id: 'f1' } as typeof malzeme.file;
    try { await open(s, { inputs: inputs({ material: 'm0' }) }); } finally { malzeme.file = had; }
    s.material = mat('m1');
    expect(s.outdated).toBe(false);
    s.material = mat('m2');
    expect(s.outdated).toBe(true);
  });
  it('an opened run while there was no material at all: one that comes later is another', async () => {
    const s = solved();
    s.material = null;
    await open(s, { inputs: inputs({ material: 'm0' }) });
    expect(s.outdated).toBe(false);
    s.material = mat('m1');
    expect(s.outdated).toBe(true);
  });
  it('a run from before the inputs were kept: only what its one case says', async () => {
    const s = solved();
    await open(s, {});
    expect(s.outdated).toBe(false);
    s.material = mat('m2');
    expect(s.outdated).toBe(false);
    s.setParam('d', 8);
    expect(s.outdated).toBe(true);
    const two = solved();
    await open(two, { rows: [row, { ...row, params: { d: 9 } }] });
    two.setParam('d', 8);
    expect(two.outdated).toBe(false);
  });
  it('no result, no mark', () => {
    const s = solved({ rows: [] });
    s.setParam('d', 11);
    expect(s.outdated).toBe(false);
  });
});

describe('Simülasyona geç →', () => {
  it('lands on the sizes: Çekme after the plate, Çentikli stays', () => {
    const s = sizes();
    s.setStep('mat');
    s.fromMalzeme();
    expect([s.step, s.view, s.templateKey]).toEqual(['sim', 'sizes', 'tensile']);
    s.selectTemplate('notched');
    s.show('result');
    s.setStep('mat');
    s.fromMalzeme();
    expect([s.step, s.view, s.templateKey]).toEqual(['sim', 'sizes', 'notched']);
  });
  it('a template that only came with the server\'s last run was not chosen by the user: Çekme', async () => {
    m(api.runStatus).mockResolvedValue(job('bitti', 'notched'));
    const s = new AppState();
    await s.init();
    s.fromMalzeme();
    expect(s.templateKey).toBe('tensile');
  });
});
