/** The hand-off from Malzeme: the server's material, the summary and what Çöz solves stay one material. */
import { describe, it, expect, vi, beforeEach } from 'vitest';

vi.mock('./api', async (orig) => {
  const real = await orig<typeof import('./api')>();
  return { ...real, fitMaterial: vi.fn(), applyCalib: vi.fn(), startCalib: vi.fn(),
    calibStatus: vi.fn(), countCases: vi.fn(), startRun: vi.fn(), runStatus: vi.fn() };
});

import * as api from './api';
import { AppState } from './store.svelte';
import { material as malzeme } from '../material/lib/store.svelte';

const m = (f: unknown) => f as ReturnType<typeof vi.fn>;
/** the material the fake server answers with; its id follows E */
const answer = (E: number, id = `m${E}`): api.FitInfo => ({
  id, E, nu: 0.3, yield_stress: 250, source: 't.csv', test_curve: null, fills: {}, missing: {}, extra: null,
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
  for (const f of [api.fitMaterial, api.applyCalib, api.startCalib, api.calibStatus, api.countCases, api.startRun, api.runStatus]) m(f).mockReset();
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
    m(api.applyCalib).mockResolvedValue({ id: 'found', E: 1, nu: 0.3, yield_stress: 250, source: 't.csv + ters çözüm (w=0.50)', test_curve: null });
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

  it('knows when Malzeme holds a value to correct, instead of asking for a test', async () => {
    const s = new AppState();
    expect(s.malzemeRefused).toBe(false);
    malzeme.result = null;
    malzeme.error = { message: 'Sabit E 1 ile 1000 GPa arasında olmalı (boş bırakırsan ölçülür).', field: 'E_fixed' };
    expect(s.malzemeRefused).toBe(true);
    malzeme.file = null; // nothing is loaded: a test is what is missing
    expect(s.malzemeRefused).toBe(false);
    malzeme.error = null;
    malzeme.table = { file_id: 't1', name: 'al.csv', rows: [[0, 250]] };
    malzeme.tableE = 200000;
    m(api.fitMaterial).mockRejectedValueOnce(new api.ApiError('E 200000 GPa olamaz', 'material', 422));
    s.followMalzeme(); await flush();
    expect(s.malzemeRefused).toBe(true);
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

describe('the server holds another material than this page (a second tab, a restart)', () => {
  const other = () => new api.ApiError('Başka malzeme.', 'material_id', 409);
  const job = { state: 'çözülüyor', rows: [], template: 'tensile' } as any;
  const ids = (f: unknown) => m(f).mock.calls.map((c: any[]) => c[0].material_id);
  const found = { id: 'found', E: 1, nu: 0.3, yield_stress: 250, source: 't.csv + ters çözüm (w=0.50)', test_curve: null };
  async function onTensile(): Promise<AppState> {
    const s = await handedOff();
    s.templates = [{ key: 'tensile', params: [{ name: 'D', default: 12 }] }, { key: 'plate', params: [] }] as any;
    s.selectTemplate('tensile');
    m(api.runStatus).mockResolvedValue(job);
    return s;
  }

  it('a run names the material on screen; the plate names none', async () => {
    const s = await onTensile();
    m(api.startRun).mockResolvedValue(job);
    await s.runStudy();
    s.selectTemplate('plate');
    await s.runStudy();
    expect(ids(api.startRun)).toEqual(['m1', undefined]);
  });

  it('sends the material again and repeats the run once, by itself', async () => {
    const s = await onTensile();
    m(api.startRun).mockRejectedValueOnce(other()).mockResolvedValueOnce(job);
    m(api.fitMaterial).mockResolvedValueOnce(answer(1, 'new'));
    await s.runStudy();
    expect(m(api.fitMaterial)).toHaveBeenCalledTimes(1);
    expect(ids(api.startRun)).toEqual(['m1', 'new']);
    expect(s.job).toEqual(job);
    expect(s.error).toBeNull();
    expect(s.fitPending).toBe(false);
  });

  it('a second refusal is shown at Çöz, not repeated', async () => {
    const s = await onTensile();
    m(api.startRun).mockRejectedValue(other());
    m(api.fitMaterial).mockResolvedValue(answer(1, 'new'));
    await s.runStudy();
    expect(m(api.startRun)).toHaveBeenCalledTimes(2);
    expect(s.error).toEqual({ message: 'Başka malzeme.', field: 'run' });
  });

  it('"busy" is not a material refusal', async () => {
    const s = await onTensile();
    m(api.startRun).mockRejectedValue(new api.ApiError('Zaten bir çözüm sürüyor.', 'run', 409));
    await s.runStudy();
    expect(m(api.startRun)).toHaveBeenCalledTimes(1);
    expect(m(api.fitMaterial)).not.toHaveBeenCalled();
  });

  it('with a found curve in use nothing is solved: the plain material comes back and the user decides', async () => {
    const s = await onTensile();
    m(api.applyCalib).mockResolvedValueOnce(found);
    await s.applyCalib();
    m(api.startRun).mockRejectedValueOnce(other());
    m(api.fitMaterial).mockResolvedValueOnce(answer(1, 'new'));
    await s.runStudy();
    expect(ids(api.startRun)).toEqual(['found']);
    expect(s.material?.source).toBe('t.csv');
    expect(s.calibApplied).toBe(false);
    expect(s.error?.field).toBe('run');
    expect(s.error?.message).toContain('Bulunan eğri artık kullanılmıyor');
    m(api.startRun).mockResolvedValueOnce(job);
    await s.runStudy();
    expect(ids(api.startRun)).toEqual(['found', 'new']);
  });

  it('a refused resend is not followed by a run', async () => {
    const s = await onTensile();
    m(api.startRun).mockRejectedValueOnce(other());
    m(api.fitMaterial).mockRejectedValueOnce(new api.ApiError('Olmadı.', 'material', 422));
    await s.runStudy();
    expect(m(api.startRun)).toHaveBeenCalledTimes(1);
    expect(s.fitError).toBe('Olmadı.');
    expect(s.error).toEqual({ message: 'Başka malzeme.', field: 'run' });
  });

  it('a material changed on this page meanwhile is not what Çöz was pressed for', async () => {
    const s = await onTensile();
    const refusal = deferred<api.JobStatus>();
    m(api.startRun).mockReturnValueOnce(refusal.promise);
    m(api.fitMaterial).mockResolvedValue(answer(2));
    const going = s.runStudy();
    await flush();
    change(10); s.followMalzeme(); await flush();
    refusal.reject(other());
    await going;
    expect(m(api.startRun)).toHaveBeenCalledTimes(1);
    expect(s.material?.E).toBe(2);
    expect(s.error?.field).toBe('run');
  });

  it('a double click on Çöz starts one run', async () => {
    const s = await onTensile();
    const first = deferred<api.JobStatus>();
    m(api.startRun).mockReturnValueOnce(first.promise);
    const a = s.runStudy(), b = s.runStudy();
    await flush();
    first.resolve(job);
    await Promise.all([a, b]);
    expect(m(api.startRun)).toHaveBeenCalledTimes(1);
  });

  it('Çöz pressed while a found curve is being applied waits for it', async () => {
    const s = await onTensile();
    const apply = deferred<api.MaterialBasics>();
    m(api.applyCalib).mockReturnValueOnce(apply.promise);
    m(api.startRun).mockResolvedValueOnce(job);
    const applying = s.applyCalib(), going = s.runStudy();
    await flush();
    expect(m(api.startRun)).not.toHaveBeenCalled();
    apply.resolve(found);
    await Promise.all([applying, going]);
    expect(ids(api.startRun)).toEqual(['found']);
  });

  it('Malzeme emptied while Çöz or ters çözüm waits: nothing is started with whatever the server holds', async () => {
    for (const start of ['runStudy', 'startCalib'] as const) {
      const s = await onTensile();
      const apply = deferred<api.MaterialBasics>();
      m(api.applyCalib).mockReturnValueOnce(apply.promise);
      const applying = s.applyCalib(), going = s[start]();
      await flush();
      const { file, result } = malzeme;
      malzeme.file = null; malzeme.result = null;
      s.followMalzeme();
      expect(s.material).toBeNull();
      apply.resolve(found);
      await Promise.all([applying, going]);
      malzeme.file = file; malzeme.result = result;
    }
    expect(m(api.startRun)).not.toHaveBeenCalled();
    expect(m(api.startCalib)).not.toHaveBeenCalled();
  });

  it('a found curve applied while the run was on its way stays', async () => {
    const s = await onTensile();
    const refusal = deferred<api.JobStatus>();
    m(api.startRun).mockReturnValueOnce(refusal.promise);
    const going = s.runStudy();
    await flush();
    m(api.applyCalib).mockResolvedValueOnce(found);
    await s.applyCalib();
    refusal.reject(other());
    await going;
    expect(m(api.fitMaterial)).not.toHaveBeenCalled();
    expect(s.calibApplied).toBe(true);
    expect(s.error?.field).toBe('run');
  });

  it('sizes taken from an old run stay in the boxes when the material is only sent again', async () => {
    const s = await onTensile();
    s.applyFills({ tensile: { D: 10 } }, {}, ['tensile']);
    s.bases.tensile = { D: 8 };
    s.origins.tensile = { D: 'run' };
    m(api.startRun).mockRejectedValueOnce(other()).mockResolvedValueOnce(job);
    m(api.fitMaterial).mockResolvedValueOnce({ ...answer(1, 'new'), fills: { tensile: { D: 10 } } });
    await s.runStudy();
    expect(m(api.startRun).mock.calls[1][0].base).toEqual({ D: 8 });
    expect(s.base.D).toBe(8);
  });

  it('ters çözüm names its material, sends it again and starts once more; not after a found curve', async () => {
    const s = await onTensile();
    m(api.startCalib).mockRejectedValueOnce(other()).mockResolvedValueOnce({ state: 'bitti' } as any);
    m(api.fitMaterial).mockResolvedValueOnce(answer(1, 'new'));
    await s.startCalib();
    expect(m(api.startCalib).mock.calls.map((c: any[]) => c[0])).toEqual(['m1', 'new']);
    m(api.applyCalib).mockResolvedValueOnce(found);
    await s.applyCalib();
    expect(m(api.applyCalib).mock.calls[0][0]).toBe('new');
    m(api.startCalib).mockReset();
    m(api.startCalib).mockRejectedValueOnce(other());
    m(api.fitMaterial).mockResolvedValueOnce(answer(1, 'newer'));
    await s.startCalib();
    expect(m(api.startCalib)).toHaveBeenCalledTimes(1);
    expect(s.error?.field).toBe('calibrate');
    expect(s.error?.message).toContain('Bulunan eğri artık kullanılmıyor');
  });

  describe('a new ters çözüm started from a found curve in use', () => {
    async function secondSearch(): Promise<AppState> {
      const s = await onTensile();
      m(api.applyCalib).mockResolvedValueOnce(found);
      await s.applyCalib();
      m(api.startCalib).mockResolvedValueOnce({ state: 'bitti', stale: false } as any);
      await s.startCalib();
      expect(m(api.startCalib)).toHaveBeenLastCalledWith('found');
      expect(s.calibApplied).toBe(false); // the new search's own curve is not in use yet
      return s;
    }

    it('Çöz after a restart solves nothing and says so', async () => {
      const s = await secondSearch();
      m(api.startRun).mockRejectedValueOnce(other());
      m(api.fitMaterial).mockResolvedValueOnce(answer(1, 'new'));
      await s.runStudy();
      expect(ids(api.startRun)).toEqual(['found']);
      expect(s.error?.field).toBe('run');
      expect(s.error?.message).toContain('Bulunan eğri artık kullanılmıyor');
      expect(s.foundCurve).toBe(false);
    });

    it('"Simülasyona geç →" sends nothing, so the search stays good', async () => {
      const s = await secondSearch();
      expect(await s.useFitMaterial()).toBe(true);
      expect(m(api.fitMaterial)).not.toHaveBeenCalled();
      expect(s.material?.id).toBe('found');
    });

    it('the material is still a found curve, until a setting in Malzeme changes', async () => {
      const s = await secondSearch();
      expect(s.foundCurve).toBe(true);
      m(api.fitMaterial).mockResolvedValueOnce(answer(4));
      change(10);
      expect(await s.useFitMaterial()).toBe(true);
      expect(s.material?.source).toBe('t.csv');
      expect(s.foundCurve).toBe(false);
    });
  });
});
