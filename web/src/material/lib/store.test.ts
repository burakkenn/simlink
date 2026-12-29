import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';

vi.mock('./api', async (orig) => {
  const real = await orig<typeof import('./api')>();
  return { ...real, load: vi.fn(), sample: vi.fn(), analyze: vi.fn() };
});

import * as api from './api';
import { AppState, AVERAGE } from './store.svelte';
import * as works from './works';

const info: api.LoadInfo = {
  file_id: 'f1', name: 'x.csv', rows: 100, columns: ['Kuvvet (N)', 'Uzama (mm)', 'Gerinim'],
  guess: [1, 0], guess_x2: null, mode_guess: 'force_extension', is_sample: false, defaults: { A0: null, L0: null },
};
const res = (E: number) => ({ results: { E }, brittle: false, auto_range: [10, 100], stress_max: 400,
  charts: {}, table: [], notes: [] }) as unknown as api.AnalyzeResult;

function deferred<T>() {
  let resolve!: (v: T) => void;
  let reject!: (e: unknown) => void;
  const promise = new Promise<T>((a, b) => { resolve = a; reject = b; });
  return { promise, resolve, reject };
}

const mocked = api.analyze as unknown as ReturnType<typeof vi.fn>;

function loaded(): AppState {
  const s = new AppState();
  s.file = info;
  s.inputs.x_col = 'Uzama (mm)';
  s.inputs.y_col = 'Kuvvet (N)';
  return s;
}

beforeEach(() => { vi.useFakeTimers(); mocked.mockReset(); });
afterEach(() => { vi.useRealTimers(); });

describe('AppState', () => {
  it('drops a stale reply that arrives after a newer one', async () => {
    const s = loaded();
    const first = deferred<api.AnalyzeResult>();
    const second = deferred<api.AnalyzeResult>();
    mocked.mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise);
    const p1 = s.runAnalyze();
    const p2 = s.runAnalyze();
    second.resolve(res(2));
    await p2;
    first.resolve(res(1));
    await p1;
    expect(s.result?.results.E).toBe(2);
    expect(s.busy).toBe(false);
  });

  it('debounces three setInput calls into one analyze', async () => {
    const s = loaded();
    mocked.mockResolvedValue(res(1));
    s.setInput('nu', 0.31);
    await vi.advanceTimersByTimeAsync(100);
    s.setInput('nu', 0.32);
    await vi.advanceTimersByTimeAsync(100);
    s.setInput('nu', 0.33);
    expect(mocked).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(250);
    expect(mocked).toHaveBeenCalledTimes(1);
    expect(mocked.mock.calls[0][0].nu).toBe(0.33);
  });

  it('keeps the previous result and exposes the field on a 422', async () => {
    const s = loaded();
    mocked.mockResolvedValueOnce(res(5));
    await s.runAnalyze();
    mocked.mockRejectedValueOnce(new api.ApiError('A₀ ve L₀ girilmeli (sıfırdan büyük).', 'A0', 422));
    await s.runAnalyze();
    expect(s.error).toEqual({ message: 'A₀ ve L₀ girilmeli (sıfırdan büyük).', field: 'A0' });
    expect(s.result?.results.E).toBe(5);
    expect(s.busy).toBe(false);
  });

  it('clears the error after a good reply', async () => {
    const s = loaded();
    mocked.mockRejectedValueOnce(new api.ApiError('x', 'A0', 422)).mockResolvedValueOnce(res(1));
    await s.runAnalyze();
    await s.runAnalyze();
    expect(s.error).toBeNull();
  });

  it('resets range to auto when columns, mode, A0 or L0 change', () => {
    for (const [key, val] of [['x_col', 'Gerinim'], ['y_col', 'Gerinim'], ['mode', 'stress_strain'],
      ['A0', 80], ['L0', 40]] as const) {
      const s = loaded();
      s.inputs.mode = 'force_extension'; // A₀ and L₀ only count there (specimen.test.ts)
      s.inputs.range = [50, 150];
      s.setInput(key, val as never);
      expect(s.inputs.range, key).toBeNull();
    }
    const s = loaded();
    s.inputs.range = [50, 150];
    s.setInput('nu', 0.25);
    expect(s.inputs.range).toEqual([50, 150]);
  });

  it('loadFile fills inputs from the server guess and analyzes', async () => {
    const s = new AppState();
    (api.load as any).mockResolvedValue(info);
    mocked.mockResolvedValue(res(3));
    await s.loadFile(new File(['a'], 'x.csv'));
    expect(s.file?.file_id).toBe('f1');
    expect(s.inputs.x_col).toBe('Uzama (mm)');
    expect(s.inputs.y_col).toBe('Kuvvet (N)');
    expect(s.inputs.mode).toBe('force_extension');
    expect(s.result?.results.E).toBe(3);
  });

  it('a file holding several specimens opens as a group with the average first', async () => {
    const s = new AppState();
    const more = [{ ...info, file_id: 'f2', name: 'x.csv #2' }, { ...info, file_id: 'f3', name: 'x.csv #3' }];
    (api.load as any).mockResolvedValue({ ...info, name: 'x.csv #1', more });
    mocked.mockResolvedValue(res(3));
    await s.loadFile(new File(['a'], 'x.csv'));
    expect(s.specimens.map((p) => p.info.file_id)).toEqual(['f1', 'f2', 'f3']);
    expect(s.isAverage).toBe(true);
    const req = mocked.mock.calls.at(-1)![0] as any;
    expect(req.specimens).toHaveLength(3);
  });

  it('loadSample applies sample defaults', async () => {
    const s = new AppState();
    (api.sample as any).mockResolvedValue({ ...info, is_sample: true, defaults: { A0: 78.5, L0: 50 } });
    mocked.mockResolvedValue(res(3));
    await s.loadSample();
    expect(s.inputs.A0).toBe(78.5);
    expect(s.inputs.L0).toBe(50);
  });

  it('a failed load reports the file error and stays empty', async () => {
    const s = new AppState();
    (api.load as any).mockRejectedValue(new api.ApiError('Okunamadı', 'file', 422));
    await s.loadFile(new File(['a'], 'x.csv'));
    expect(s.file).toBeNull();
    expect(s.error?.field).toBe('file');
  });

  it('reset clears everything and ignores in-flight replies', async () => {
    const s = loaded();
    const d = deferred<api.AnalyzeResult>();
    mocked.mockReturnValueOnce(d.promise);
    const p = s.runAnalyze();
    s.reset();
    d.resolve(res(9));
    await p;
    expect(s.file).toBeNull();
    expect(s.result).toBeNull();
    expect(s.busy).toBe(false);
  });

  it('a stale error does not clobber a newer success', async () => {
    const s = loaded();
    const a = deferred<api.AnalyzeResult>();
    const b = deferred<api.AnalyzeResult>();
    mocked.mockReturnValueOnce(a.promise).mockReturnValueOnce(b.promise);
    const p1 = s.runAnalyze();
    const p2 = s.runAnalyze();
    b.resolve(res(2));
    await p2;
    a.reject(new api.ApiError('eski', 'A0', 422));
    await p1;
    expect(s.error).toBeNull();
    expect(s.result?.results.E).toBe(2);
  });

  it('a stale success does not clear a newer error', async () => {
    const s = loaded();
    const a = deferred<api.AnalyzeResult>();
    const b = deferred<api.AnalyzeResult>();
    mocked.mockReturnValueOnce(a.promise).mockReturnValueOnce(b.promise);
    const p1 = s.runAnalyze();
    const p2 = s.runAnalyze();
    b.reject(new api.ApiError('yeni', 'nu', 422));
    await p2;
    a.resolve(res(1));
    await p1;
    expect(s.error?.field).toBe('nu');
    expect(s.result).toBeNull();
  });

  it('a failed load over a loaded file keeps result, un-dimmed and the pending recalculation', async () => {
    const s = loaded();
    mocked.mockResolvedValue(res(5));
    await s.runAnalyze();
    s.setInput('nu', 0.4); // recalculation now pending
    (api.load as any).mockRejectedValue(new api.ApiError('Okunamadı', 'file', 422));
    await s.loadFile(new File(['a'], 'bad.csv'));
    expect(s.error?.field).toBe('file');
    expect(s.file?.file_id).toBe('f1');
    expect(s.result?.results.E).toBe(5);
    expect(s.inputs.nu).toBe(0.4);
    await vi.advanceTimersByTimeAsync(250);
    expect(mocked).toHaveBeenCalledTimes(2); // the pending analyze still ran
    expect(s.pending).toBe(false);
  });
});

describe('several specimens', () => {
  const avg = () => ({ ...res(1), stats: { n_specimens: 3, sd: {} },
    members: [1, 2, 3].map((E) => ({ E, uts: 400, warn: false, error: null })) }) as api.AnalyzeResult;
  const last = () => mocked.mock.calls.at(-1)![0] as any;

  async function three(): Promise<AppState> {
    const s = new AppState();
    (api.load as any).mockImplementation(async (f: File) => ({ ...info, file_id: f.name, name: f.name }));
    mocked.mockImplementation(async (r: any) => ('specimens' in r ? avg() : res(7)));
    await s.loadFiles(['n10.csv', 'n2.csv', 'n1.csv'].map((n) => new File(['a'], n)));
    return s;
  }

  it('shows the average first, files in natural order', async () => {
    const s = await three();
    expect(s.isAverage).toBe(true);
    expect(last().specimens.map((x: any) => x.file_id)).toEqual(['n1.csv', 'n2.csv', 'n10.csv']);
    expect(s.members).toHaveLength(3);
  });

  it('one file keeps the single-test screen', async () => {
    const s = await three();
    await s.loadFiles([new File(['a'], 'tek.csv')]);
    expect(s.multi).toBe(false);
    expect(last().file_id).toBe('tek.csv');
  });

  it('A0 typed on the average screen goes to all, on a specimen only to that one', async () => {
    const s = await three();
    s.setInput('A0', 78.5);
    await s.show(1);
    expect(s.inputs.A0).toBe(78.5);
    expect(last().file_id).toBe('n2.csv');
    s.setInput('A0', 80);
    s.setInput('range', [50, 150]);
    await s.show(AVERAGE);
    expect(last().specimens.map((x: any) => x.A0)).toEqual([78.5, 80, 78.5]);
    expect(last().specimens.map((x: any) => x.range)).toEqual([null, [50, 150], null]);
    expect(s.inputs.A0).toBeNull(); // they differ
    expect(s.inputs.range).toBeNull();
  });

  it('the continuation column follows the guess and reaches every request', async () => {
    const s = new AppState();
    const cols = ['Ext (%)', 'Load (kN)', 'Crosshead (mm)'];
    (api.load as any).mockImplementation(async (f: File) => ({ ...info, file_id: f.name, name: f.name,
      columns: cols, guess: [0, 1], guess_x2: 2 }));
    mocked.mockImplementation(async (r: any) => ('specimens' in r ? avg() : res(7)));
    await s.loadFiles([new File(['a'], 'tek.csv')]);
    expect(last().x2_col).toBe('Crosshead (mm)');
    s.setInput('x2_col', null);
    await vi.runAllTimersAsync();
    expect(last().x2_col).toBeNull();
    await s.loadFiles(['a.csv', 'b.csv'].map((n) => new File(['a'], n)));
    expect(last().specimens.map((x: any) => x.x2_col)).toEqual(['Crosshead (mm)', 'Crosshead (mm)']);
  });

  it('nu is shared by every view', async () => {
    const s = await three();
    s.setInput('nu', 0.28);
    await s.show(0);
    expect(last().nu).toBe(0.28);
  });

  it('a specimen can be left out, but never the last one', async () => {
    const s = await three();
    await s.toggle(0);
    expect(last().specimens.map((x: any) => x.included)).toEqual([false, true, true]);
    await s.toggle(1);
    await s.toggle(2);
    expect(s.specimens.map((x) => x.included)).toEqual([false, false, true]);
  });

  it('E typed for one specimen starts the range of all of them again: they share E', async () => {
    const s = await three();
    for (const x of s.specimens) x.own.range = [50, 120];
    await s.show(0);
    s.setInput('E_fixed', 200);
    expect([s.inputs.range, ...s.specimens.map((x) => x.own.range)]).toEqual([null, null, null, null]);
  });

  it('a specimen left out while another one is on the screen stays out after a reload', async () => {
    const s = await three(), kept = vi.spyOn(works, 'saveWork');
    await s.show(0);
    kept.mockClear();
    await s.toggle(1);
    expect((kept.mock.calls.at(-1)![1]).specimens.map((x) => x.included)).toEqual([true, false, true]);
    kept.mockRestore();
  });

  it('a failing specimen never shows the previous view under its name', async () => {
    const s = await three();
    mocked.mockRejectedValueOnce(new api.ApiError('A₀', 'A0', 422));
    await s.show(0);
    expect(s.result).toBeNull();
    expect(s.error?.field).toBe('A0');
  });

  it('unreadable files are skipped and named', async () => {
    const s = await three();
    (api.load as any).mockImplementation(async (f: File) => {
      if (f.name === 'bozuk.csv') throw new api.ApiError('x', 'file', 422);
      return { ...info, file_id: f.name, name: f.name };
    });
    await s.loadFiles(['a.csv', 'bozuk.csv', 'c.csv'].map((n) => new File(['a'], n)));
    expect(s.specimens).toHaveLength(2);
    expect(s.skipped).toContain('bozuk.csv');
  });

  it('adding to one open file makes a group that keeps its inputs', async () => {
    const s = new AppState();
    (api.load as any).mockImplementation(async (f: File) => ({ ...info, file_id: f.name, name: f.name }));
    mocked.mockImplementation(async (r: any) => ('specimens' in r ? avg() : res(7)));
    await s.loadFiles([new File(['a'], 'ilk.csv')]);
    s.setInput('A0', 78.5);
    s.setInput('L0', 50);
    await s.addFiles(['b.csv', 'c.csv'].map((n) => new File(['a'], n)));
    expect(s.isAverage).toBe(true);
    expect(last().specimens.map((x: any) => [x.file_id, x.A0, x.L0])).toEqual(
      [['ilk.csv', 78.5, 50], ['b.csv', 78.5, 50], ['c.csv', 78.5, 50]]);
  });

  it('adding to a group appends and respects the limit', async () => {
    const s = await three();
    await s.addFiles([new File(['a'], 'n4.csv')]);
    expect(s.specimens.map((x) => x.info.name)).toEqual(['n1.csv', 'n2.csv', 'n10.csv', 'n4.csv']);
    await s.addFiles(Array.from({ length: 27 }, (_, k) => new File(['a'], `x${k}.csv`)));
    expect(s.specimens).toHaveLength(4);
    expect(s.error?.field).toBe('file');
  });
});

describe('recent works', () => {
  const mem = () => {
    const m = new Map<string, string>();
    return { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v),
      removeItem: (k: string) => void m.delete(k) };
  };
  const loadMock = api.load as unknown as ReturnType<typeof vi.fn>;

  it('a calculated work is remembered and reopened after a reload', async () => {
    const kv = mem();
    const s = new AppState(kv);
    loadMock.mockResolvedValueOnce(info);
    mocked.mockResolvedValue(res(1));
    await s.loadFile(new File(['x'], 'x.csv'));
    s.setInput('A0', 19.7);
    await vi.advanceTimersByTimeAsync(300);
    s.setTitle('B serisi');
    expect(s.recent).toHaveLength(1);

    const again = new AppState(kv); // page reload
    await again.restore();
    expect(again.file?.file_id).toBe('f1');
    expect(again.inputs.A0).toBe(19.7);
    expect(again.title).toBe('B serisi');
  });

  it('"Boş hâle dön" keeps the list but nothing reopens on reload', async () => {
    const kv = mem();
    const s = new AppState(kv);
    loadMock.mockResolvedValueOnce(info);
    mocked.mockResolvedValue(res(1));
    await s.loadFile(new File(['x'], 'x.csv'));
    s.reset();
    const again = new AppState(kv);
    await again.restore();
    expect(again.file).toBeNull();
    expect(again.recent).toHaveLength(1);
  });

  it('a work whose file the server lost is dropped with a note when reopened by hand', async () => {
    const kv = mem();
    const s = new AppState(kv);
    loadMock.mockResolvedValueOnce(info);
    mocked.mockResolvedValue(res(1));
    await s.loadFile(new File(['x'], 'x.csv'));
    const again = new AppState(kv);
    mocked.mockRejectedValue(new api.ApiError('Dosya bulunamadı, tekrar yükle.', 'file'));
    await again.open(again.recent[0].id);
    expect(again.file).toBeNull();
    expect(again.recent).toHaveLength(0);
    expect(again.notice).toContain('x.csv');
  });

  it('restore reopens newest work', async () => {
    const kv = mem();
    const s = new AppState(kv);
    mocked.mockResolvedValue(res(1));
    loadMock.mockResolvedValueOnce(info).mockResolvedValueOnce({ ...info, file_id: 'f2', name: 'y.csv' });
    await s.loadFile(new File(['x'], 'x.csv'));
    await s.loadFile(new File(['y'], 'y.csv'));
    kv.removeItem('materialfit.current'); // nothing says which one was open: the newest one is taken
    const again = new AppState(kv);
    await again.restore();
    expect(again.file?.file_id).toBe('f2');
  });

  it('restore with missing file shows empty state', async () => {
    const kv = mem();
    const s = new AppState(kv);
    loadMock.mockResolvedValueOnce(info);
    mocked.mockResolvedValue(res(1));
    await s.loadFile(new File(['x'], 'x.csv'));
    const again = new AppState(kv);
    mocked.mockRejectedValue(new api.ApiError('Dosya bulunamadı, tekrar yükle.', 'file'));
    await again.restore();
    expect(again.file).toBeNull();
    expect(again.notice).toBeNull();
    expect(again.error).toBeNull();
    expect(again.recent).toHaveLength(1); // one failed start must not delete it
    const later = new AppState(kv);
    mocked.mockResolvedValue(res(1));
    await later.restore();
    expect(later.file?.name).toBe('x.csv'); // the next start opens it as if nothing had happened
  });

  it('a file that is there but cannot be read deletes nothing', async () => {
    const kv = mem();
    const s = new AppState(kv);
    loadMock.mockResolvedValueOnce(info);
    mocked.mockResolvedValue(res(1));
    await s.loadFile(new File(['x'], 'x.csv'));
    mocked.mockRejectedValue(new api.ApiError('Dosya okunamadı.', 'read', 422));
    const start = new AppState(kv);
    await start.restore();
    expect(start.hasWork).toBe(false);
    expect(start.error).toBeNull();
    expect(start.recent).toHaveLength(1);
    await start.open(start.recent[0].id); // by hand: says why
    expect(start.hasWork).toBe(false);
    expect(start.error).toEqual({ message: 'Dosya okunamadı.', field: 'read' });
    expect(start.recent).toHaveLength(1);
  });

  it('loading the same unnamed file again does not fill the list with copies', async () => {
    const kv = mem();
    const s = new AppState(kv);
    mocked.mockResolvedValue(res(1));
    loadMock.mockResolvedValueOnce(info).mockResolvedValueOnce({ ...info, file_id: 'f2' });
    await s.loadFile(new File(['x'], 'x.csv'));
    await s.loadFile(new File(['x'], 'x.csv'));
    expect(s.recent).toHaveLength(1);
    expect(s.recent[0].specimens[0].info.file_id).toBe('f2');
  });
});

describe('fixed E', () => {
  it('is typed in GPa and sent in MPa; empty means measured', () => {
    const s = loaded();
    expect((s.request() as api.AnalyzeReq).E_fixed).toBeNull();
    s.setInput('E_fixed', 104);
    expect((s.request() as api.AnalyzeReq).E_fixed).toBe(104000);
  });
  it('fixing E drops a hand-picked E range', () => {
    const s = loaded();
    s.setInput('range', [40, 150]);
    s.setInput('E_fixed', 110);
    expect(s.inputs.range).toBeNull();
  });
});

describe('hand-off bodies', () => {
  it('a single specimen: requestBody is what request() sends, averageBody is null', () => {
    const s = loaded();
    s.setInput('E_fixed', 70);
    expect(s.requestBody()).toEqual(s.request());
    expect((s.requestBody() as api.AnalyzeReq).E_fixed).toBe(70000);
    expect(s.averageBody()).toBeNull();
  });
  it('nothing is open: both are null', () => {
    const s = new AppState();
    expect(s.requestBody()).toBeNull();
    expect(s.averageBody()).toBeNull();
  });
  it('an average: averageBody is what request() sends', async () => {
    const s = new AppState();
    mocked.mockResolvedValue(res(1));
    (api.load as any).mockResolvedValueOnce(info).mockResolvedValueOnce({ ...info, file_id: 'f2' });
    await s.loadFiles([new File(['x'], 'a.csv'), new File(['x'], 'b.csv')]);
    expect(s.isAverage).toBe(true);
    const body = s.averageBody()!;
    expect(body.specimens).toHaveLength(2);
    expect(s.request()).toEqual(body);
  });
});
