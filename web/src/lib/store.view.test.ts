/** Which screen of Simülasyon is open: pick → sizes → result, with a page of the side panel on top. */
import { beforeEach, afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('./api', async (orig) => {
  const real = await orig<typeof import('./api')>();
  return { ...real, templates: vi.fn(), startRun: vi.fn(), runStatus: vi.fn(), countCases: vi.fn(), setCompare: vi.fn(),
    calibStatus: vi.fn(), openRun: vi.fn(), refineRun: vi.fn(), runCurves: vi.fn() };
});
vi.mock('./theme', () => ({ saveStep: vi.fn() }));

import * as api from './api';
import { AppState, POLL_MS } from './store.svelte';

const m = (f: unknown) => f as ReturnType<typeof vi.fn>;
const row = { params: { d: 7 }, status: 'tamam', outputs: {}, flags: [] } as unknown as api.CaseRow;
const job = (state: api.JobState, template: api.TemplateKey = 'plate', rows = state === 'bitti' ? [row] : []): api.JobStatus =>
  ({ state, i: 0, n: 1, rows, folder: null, error: null, template, stopping: false });
const template = (key: api.TemplateKey): api.TemplateInfo => ({ key, title: key, explanation_md: '', main_output: 'F_max',
  params: [{ name: 'd', label: 'd', unit: 'mm', default: 10, min: 1, max: 90 }] });
const ALL = (['plate', 'tensile', 'flat', 'notched'] as const).map(template);

beforeEach(() => {
  vi.useFakeTimers();
  for (const f of [api.templates, api.startRun, api.runStatus, api.countCases, api.setCompare, api.calibStatus, api.openRun, api.refineRun, api.runCurves]) m(f).mockReset();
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
    m(api.runCurves).mockResolvedValue({ template: 'plate', label: 'x', curves: [] });
    await s.compareRun({ template: 'plate', folder: 'x' } as api.RunInfo);
    expect(s.view).toBe('result');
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
  it.each(['çözülüyor', 'bitti'] as const)('a job that is "%s" opens on its own result', async (state) => {
    m(api.runStatus).mockResolvedValue(job(state, 'flat'));
    const s = new AppState();
    await s.init();
    expect([s.view, s.templateKey, s.tensileKey]).toEqual(['result', 'flat', 'flat']);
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
