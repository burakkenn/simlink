/** The hand-off from Malzeme: the server's material, the summary and what Çöz solves stay one material. */
import { describe, it, expect, vi, beforeEach } from 'vitest';

vi.mock('./api', async (orig) => {
  const real = await orig<typeof import('./api')>();
  return { ...real, fitMaterial: vi.fn(), setMaterial: vi.fn(), loadFile: vi.fn(), applyCalib: vi.fn(),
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
  for (const f of [api.fitMaterial, api.setMaterial, api.loadFile, api.applyCalib, api.calibStatus, api.countCases, api.startRun]) m(f).mockReset();
  m(api.calibStatus).mockResolvedValue({ state: 'boşta' });
  malzeme.file = { file_id: 'f1', name: 't.csv', rows: 3, columns: ['e', 's'], guess: [0, 1], guess_x2: null,
    mode_guess: 'stress_strain', is_sample: false, defaults: { A0: null, L0: null } };
  malzeme.inputs.E_fixed = null;
  malzeme.result = { results: {} } as any;
  malzeme.pending = false;
  malzeme.error = null;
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
    expect(malzeme.error).toEqual({ message: 'Olmadı.', field: 'genel' });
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

  it('the material card waits for a fit on its way, so the card material is the last one the server gets', async () => {
    const s = await handedOff();
    const fit = deferred<api.FitInfo>();
    m(api.fitMaterial).mockReturnValueOnce(fit.promise);
    change(10); s.followMalzeme(); await flush();
    m(api.loadFile).mockResolvedValue({ file_id: 'c', name: 'c.csv', columns: ['a', 'b'], guess: [0, 1] });
    m(api.setMaterial).mockResolvedValue(answer(99));
    const loading = s.loadFile(new File(['x'], 'c.csv'));
    await flush();
    expect(m(api.setMaterial)).not.toHaveBeenCalled();
    fit.resolve(answer(10));
    await loading;
    expect(s.material?.E).toBe(99);
    expect(s.fromFit).toBe(false);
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

describe('after a reload', () => {
  it('hands the restored Malzeme work over', async () => {
    const s = new AppState();
    m(api.fitMaterial).mockResolvedValueOnce(answer(7));
    await s.restoreFit();
    expect(s.fromFit).toBe(true);
    expect(s.material?.E).toBe(7);
  });

  it('leaves a material loaded by the card, and an emptied Malzeme, alone', async () => {
    const s = new AppState();
    s.material = answer(9);
    await s.restoreFit();
    s.material = null;
    malzeme.file = null;
    malzeme.result = null;
    await s.restoreFit();
    expect(m(api.fitMaterial)).not.toHaveBeenCalled();
    expect(s.fromFit).toBe(false);
  });
});
