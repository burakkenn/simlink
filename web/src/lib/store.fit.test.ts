/** The hand-off from Malzeme: the server's material, the summary and what Çöz solves stay one material. */
import { describe, it, expect, vi, beforeEach } from 'vitest';

vi.mock('./api', async (orig) => {
  const real = await orig<typeof import('./api')>();
  return { ...real, fitMaterial: vi.fn(), applyCalib: vi.fn(), startCalib: vi.fn(),
    calibStatus: vi.fn(), countCases: vi.fn(), startRun: vi.fn() };
});

import * as api from './api';
import { AppState } from './store.svelte';
import { material as malzeme } from '../material/lib/store.svelte';

const m = (f: unknown) => f as ReturnType<typeof vi.fn>;
const answer = (E: number): api.FitInfo => ({
  E, nu: 0.3, yield_stress: 250, source: 't.csv', test_curve: null, fills: {}, missing: {}, extra: null,
});

function deferred<T>() {
  let resolve!: (v: T) => void, reject!: (e: unknown) => void;
  const promise = new Promise<T>((a, b) => { resolve = a; reject = b; });
  return { promise, resolve, reject };
}
/** lets every queued promise step run */
const flush = () => new Promise((r) => setTimeout(r, 0));
const sentE = (i: number) => (m(api.fitMaterial).mock.calls[i][0] as any).single.E_fixed;

beforeEach(() => {
  for (const f of [api.fitMaterial, api.applyCalib, api.startCalib, api.calibStatus, api.countCases, api.startRun]) m(f).mockReset();
  m(api.calibStatus).mockResolvedValue({ state: 'boşta' });
  malzeme.file = { file_id: 'f1', name: 't.csv', rows: 3, columns: ['e', 's'], guess: [0, 1], guess_x2: null,
    mode_guess: 'stress_strain', is_sample: false, defaults: { A0: null, L0: null } };
  malzeme.inputs.E_fixed = null;
  malzeme.result = { results: {} } as any;
  malzeme.pending = false;
  malzeme.error = null;
  malzeme.table = null;
  malzeme.tableE = null;
  malzeme.restored = false;
  Object.assign(malzeme.inputs, { shape: 'round', D: null, width: null, thickness: null, L0: null });
});

/** a simulation whose material already came from Malzeme */
async function handedOff(): Promise<AppState> {
  const s = new AppState();
  m(api.fitMaterial).mockResolvedValueOnce(answer(1));
  expect(await s.useFitMaterial()).toBe(true);
  m(api.fitMaterial).mockClear();
  return s;
}
/** Malzeme's inputs change and its own analysis has answered */
function change(E: number) { malzeme.inputs.E_fixed = E; }

describe('hand-off sequencing', () => {
  it('is pending from the change on, and Çöz does nothing until the new material is in', async () => {
    const s = await handedOff();
    expect(s.fitPending).toBe(false);
    malzeme.pending = true; // typed: Malzeme has not recalculated yet
    expect(s.fitPending).toBe(true);
    s.followMalzeme();
    expect(m(api.fitMaterial)).not.toHaveBeenCalled(); // waits for Malzeme's own answer
    change(70);
    malzeme.pending = false;
    expect(s.fitPending).toBe(true);
    await s.runStudy();
    expect(m(api.startRun)).not.toHaveBeenCalled();
    m(api.fitMaterial).mockResolvedValueOnce(answer(2));
    s.followMalzeme();
    await flush();
    expect(s.fitPending).toBe(false);
    expect(s.material?.E).toBe(2);
  });

  it('sends one fit at a time and the latest body last', async () => {
    const s = await handedOff();
    const first = deferred<api.FitInfo>(), last = deferred<api.FitInfo>();
    m(api.fitMaterial).mockReturnValueOnce(first.promise).mockReturnValueOnce(last.promise);
    change(10); s.followMalzeme(); await flush();
    change(20); s.followMalzeme();
    change(30); s.followMalzeme(); await flush();
    expect(m(api.fitMaterial)).toHaveBeenCalledTimes(1);
    first.resolve(answer(10));
    await flush();
    expect(m(api.fitMaterial)).toHaveBeenCalledTimes(2);
    expect(sentE(1)).toBe(30000);
    expect(s.material?.E).toBe(1); // the outdated answer is not shown
    expect(s.fitPending).toBe(true);
    last.resolve(answer(30));
    await flush();
    expect(s.material?.E).toBe(30);
    expect(s.fitPending).toBe(false);
  });

  it('a refused fit releases Çöz and leaves no material', async () => {
    const s = await handedOff();
    m(api.fitMaterial).mockRejectedValueOnce(new api.ApiError('Olmadı.', 'material', 422));
    change(10); s.followMalzeme(); await flush();
    expect(s.fitPending).toBe(false);
    expect(s.material).toBeNull();
    expect(s.fitError).toBe('Olmadı.');
  });

  it('a lost result releases Çöz, leaves no material, and drops the answer on its way', async () => {
    const s = await handedOff();
    const late = deferred<api.FitInfo>();
    m(api.fitMaterial).mockReturnValueOnce(late.promise);
    change(10); s.followMalzeme(); await flush();
    malzeme.result = null;
    s.followMalzeme();
    expect(s.fitPending).toBe(false);
    late.resolve(answer(10));
    await flush();
    expect(s.material).toBeNull();
  });

  it('a fit waits for a found curve being applied', async () => {
    const s = await handedOff();
    const apply = deferred<api.MaterialBasics>();
    m(api.applyCalib).mockReturnValueOnce(apply.promise);
    const applying = s.applyCalib();
    m(api.fitMaterial).mockResolvedValueOnce(answer(10));
    change(10); s.followMalzeme(); await flush();
    expect(m(api.fitMaterial)).not.toHaveBeenCalled();
    apply.resolve(answer(5));
    await applying;
    await flush();
    expect(s.material?.E).toBe(10);
  });
});

describe('always one material', () => {
  it('follows a restored work without any button', async () => {
    const s = new AppState();
    m(api.fitMaterial).mockResolvedValueOnce(answer(7));
    s.followMalzeme();
    await flush();
    expect(s.material?.E).toBe(7);
  });

  it('nothing in Malzeme: nothing is sent and there is no material', async () => {
    malzeme.file = null;
    malzeme.result = null;
    const s = new AppState();
    s.followMalzeme();
    await flush();
    expect(m(api.fitMaterial)).not.toHaveBeenCalled();
    expect(s.material).toBeNull();
    expect(await s.useFitMaterial()).toBe(false);
  });

  it('nothing is sent before Malzeme has its own answer, and a refusal keeps its reason', async () => {
    const s = new AppState();
    malzeme.pending = true;
    m(api.fitMaterial).mockRejectedValueOnce(new api.ApiError('Olmadı.', 'material', 422));
    const going = s.useFitMaterial();
    await flush();
    expect(m(api.fitMaterial)).not.toHaveBeenCalled();
    malzeme.pending = false;
    expect(await going).toBe(false);
    malzeme.error = null; // Malzeme's own success clears its errors
    s.followMalzeme();
    await flush();
    expect(s.material).toBeNull();
    expect(s.fitError).toBe('Olmadı.');
    m(api.fitMaterial).mockResolvedValueOnce(answer(3));
    change(10); s.followMalzeme(); await flush();
    expect(s.fitError).toBeNull();
  });

  it('the button still hands over when Malzeme changes while the first request is in flight', async () => {
    const s = new AppState();
    const first = deferred<api.FitInfo>();
    m(api.fitMaterial).mockReturnValueOnce(first.promise).mockResolvedValueOnce(answer(2));
    const going = s.useFitMaterial();
    await flush();
    malzeme.pending = true;
    change(10);
    first.resolve(answer(1));
    await flush();
    malzeme.pending = false;
    expect(await going).toBe(true);
    expect(s.material?.E).toBe(2);
  });

  it('switching the specimen during the first analysis still ends with a material', async () => {
    const s = new AppState();
    const first = deferred<api.FitInfo>();
    m(api.fitMaterial).mockReturnValueOnce(first.promise).mockResolvedValueOnce(answer(2));
    s.followMalzeme();
    await flush();
    malzeme.result = null; malzeme.pending = true; // the other specimen is being analysed
    s.followMalzeme();
    first.resolve(answer(1));
    await flush();
    change(5); malzeme.result = { results: {} } as any; malzeme.pending = false;
    s.followMalzeme();
    await new Promise((r) => setTimeout(r, 120));
    expect(s.material?.E).toBe(2);
  });

  it('a found curve survives until the Malzeme inputs really change', async () => {
    const s = await handedOff();
    m(api.applyCalib).mockResolvedValue({ E: 1, nu: 0.3, yield_stress: 250, source: 't.csv + ters çözüm (w=0.50)', test_curve: null });
    await s.applyCalib();
    s.followMalzeme();
    expect(await s.useFitMaterial()).toBe(true); // the button does not undo it
    expect(m(api.fitMaterial)).not.toHaveBeenCalled();
    expect(s.material?.source).toContain('ters çözüm');
    m(api.fitMaterial).mockResolvedValueOnce(answer(4));
    change(10); s.followMalzeme(); await flush();
    expect(s.material?.source).toBe('t.csv');
  });

  it('ters çözüm waits for a pending material, like Çöz', async () => {
    const s = await handedOff();
    malzeme.pending = true;
    await s.startCalib();
    expect(m(api.startCalib)).not.toHaveBeenCalled();
  });

  it('a table goes over with E in MPa; without E there is nothing to send', async () => {
    const s = new AppState();
    malzeme.file = null;
    malzeme.result = null;
    malzeme.table = { file_id: 't1', name: 'al.csv', rows: [[0, 250]] };
    expect(s.fitBody()).toBeNull();
    expect(await s.useFitMaterial()).toBe(false);
    malzeme.tableE = 70.2;
    expect(s.fitBody()).toEqual({ table: { file_id: 't1', E: 70200, nu: 0.3 }, specimen: null });
    malzeme.inputs.L0 = 25;
    expect(s.fitBody()?.specimen).toMatchObject({ shape: 'round', L0: 25 });
    malzeme.inputs.L0 = null;
    malzeme.inputs.shape = 'flat';
    expect(s.fitBody()?.specimen).toMatchObject({ shape: 'flat', width: null });
  });

  it('a Workbench CSV file has no test shape: loading one keeps the model shape', async () => {
    const s = new AppState();
    s.templates = [{ key: 'tensile', params: [] }, { key: 'flat', params: [] }] as any;
    s.selectTemplate('tensile');
    s.setModelShape('flat');
    malzeme.file = null;
    malzeme.result = null;
    malzeme.table = { file_id: 't2', name: 'al.csv', rows: [[0, 250]] };
    malzeme.tableE = 70;
    m(api.fitMaterial).mockResolvedValueOnce(answer(1));
    s.followMalzeme();
    await flush();
    expect(s.material).not.toBeNull();
    expect(s.templateKey).toBe('flat');
  });

  it('an automatic resend never shows an old refusal at the button, not even while it is on its way', async () => {
    const s = new AppState();
    m(api.fitMaterial).mockRejectedValueOnce(new api.ApiError('Olmadı.', 'material', 422));
    change(5); s.followMalzeme(); await flush();
    const held = deferred<api.FitInfo>();
    m(api.fitMaterial).mockReturnValueOnce(held.promise);
    change(6); s.followMalzeme(); await flush();
    expect(s.buttonError).toBeNull();
    held.resolve(answer(1));
    await flush();
    expect(s.buttonError).toBeNull();
  });

  it('a refusal shows at the button only for what the button was pressed for', async () => {
    const s = new AppState();
    m(api.fitMaterial).mockRejectedValueOnce(new api.ApiError('Olmadı.', 'material', 422));
    change(5); s.followMalzeme(); await flush();
    expect(s.fitError).toBe('Olmadı.');
    expect(s.buttonError).toBeNull(); // sent by itself: only the summary says so
    m(api.fitMaterial).mockRejectedValueOnce(new api.ApiError('Olmadı.', 'material', 422));
    expect(await s.useFitMaterial()).toBe(false);
    expect(s.buttonError).toBe('Olmadı.');
    m(api.fitMaterial).mockRejectedValueOnce(new api.ApiError('Yine olmadı.', 'material', 422));
    change(6); s.followMalzeme(); await flush();
    expect(s.fitError).toBe('Yine olmadı.');
    expect(s.buttonError).toBeNull();
  });

  it('the model shape follows the test shape; the model alone never moves the test', async () => {
    const s = new AppState();
    malzeme.inputs.shape = 'flat';
    m(api.fitMaterial).mockResolvedValue(answer(1));
    s.followMalzeme(); await flush();
    expect(s.modelShape).toBe('flat');
    s.setModelShape('round');
    change(10); s.followMalzeme(); await flush();
    expect(s.modelShape).toBe('round'); // the test's shape did not change
    expect(malzeme.inputs.shape).toBe('flat');
    malzeme.inputs.shape = 'round'; s.followMalzeme(); await flush();
    malzeme.inputs.shape = 'flat'; s.followMalzeme(); await flush();
    expect(s.modelShape).toBe('flat');
  });
});
