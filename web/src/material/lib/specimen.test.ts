/** Numune bilgisi and the Workbench table in the Malzeme store. */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';

vi.mock('./api', async (orig) => {
  const real = await orig<typeof import('./api')>();
  return { ...real, load: vi.fn(), analyze: vi.fn(), loadTable: vi.fn(), getTable: vi.fn() };
});

import * as api from './api';
import { AppState, AVERAGE, DEBOUNCE_MS } from './store.svelte';
import { listWorks, workLabel, type KV } from './works';

const m = (f: unknown) => f as ReturnType<typeof vi.fn>;
const info = (id: string, over: Partial<api.LoadInfo> = {}): api.LoadInfo => ({
  file_id: id, name: `${id}.csv`, rows: 9, columns: ['e', 's'], guess: [0, 1], guess_x2: null,
  mode_guess: 'force_extension', is_sample: false, defaults: { A0: null, L0: null }, ...over,
});
const result = { results: { E: 200000 }, brittle: false, auto_range: [1, 2], stress_max: 3, charts: {}, table: [], notes: [] };
const table: api.TableInfo = { file_id: 't1', name: 'al.csv', rows: [[0, 250], [1, 382]] };
function memory(): KV {
  const d = new Map<string, string>();
  return { getItem: (k) => d.get(k) ?? null, setItem: (k, v) => void d.set(k, v), removeItem: (k) => void d.delete(k) };
}
const file = new File(['x'], 'x.csv');

beforeEach(() => {
  vi.useFakeTimers();
  for (const f of [api.load, api.analyze, api.loadTable, api.getTable]) m(f).mockReset();
  m(api.analyze).mockResolvedValue(result);
  m(api.loadTable).mockResolvedValue(table);
  m(api.getTable).mockResolvedValue(table);
});
afterEach(() => vi.useRealTimers());

async function opened(i = info('a'), kv: KV | null = null): Promise<AppState> {
  const s = new AppState(kv);
  m(api.load).mockResolvedValueOnce(i);
  await s.loadFile(file);
  return s;
}

describe('A₀ and the sizes', () => {
  it('sizes fill A₀; a typed A₀ stays until a size or the shape changes', async () => {
    const s = await opened();
    s.setInput('D', 10);
    expect(s.inputs.A0).toBe(Math.PI * 25);
    s.setInput('A0', 80);
    s.setInput('L0', 50);
    s.setInput('nu', 0.33);
    expect(s.inputs.A0).toBe(80);
    s.setInput('D', 12);
    expect(s.inputs.A0).toBe(Math.PI * 36);
    s.setInput('shape', 'flat'); // no width yet: the round area says nothing about a flat specimen
    expect(s.inputs.A0).toBeNull();
    s.setInput('width', 12.7);
    s.setInput('thickness', 3.175);
    expect(s.inputs.A0).toBe(12.7 * 3.175);
  });

  it('an A₀ from the file header stays while the sizes are incomplete, and never invents a D or a width', async () => {
    const s = await opened(info('a', { defaults: { A0: 19.68, L0: 25 }, defaults_from_file: true }));
    s.setInput('shape', 'flat');
    s.setInput('width', 6);
    expect(s.inputs.A0).toBe(19.68);
    expect(s.specimenBody()).toMatchObject({ shape: 'flat', width: 6, thickness: null, D: null, L0: 25 });
    s.setInput('shape', 'round');
    s.setInput('A0', 50);
    expect(s.specimenBody()).toMatchObject({ D: null, width: null, thickness: null });
  });

  it('sizes that give the header’s own A₀ leave it as the file’s: clearing one keeps A₀ and the E range', async () => {
    const s = await opened(info('a', { defaults: { A0: 19.68, L0: 25 }, defaults_from_file: true }));
    s.setInput('shape', 'flat');
    s.setInput('range', [100, 200]);
    s.setInput('width', 6.15);
    s.setInput('thickness', 3.2); // 6.15 × 3.2 = 19.680000000000003
    expect(s.inputs.A0).toBe(19.68);
    s.setInput('thickness', null);
    expect(s.inputs.A0).toBe(19.68);
    expect(s.inputs.range).toEqual([100, 200]);
    s.setInput('thickness', 3.3); // another area: no longer the file's
    expect(s.inputs.A0).toBe(6.15 * 3.3);
  });

  it('only the sizes of the chosen shape are sent', async () => {
    const s = await opened();
    s.setInput('D', 10);
    s.setInput('shape', 'flat');
    s.setInput('width', 12);
    expect(s.specimenBody()).toMatchObject({ shape: 'flat', D: null, width: 12 });
  });

  it('the analysis gets the exact A₀ of the sizes, not the rounded one of the box; a typed one as typed', async () => {
    const s = await opened();
    s.setInput('D', 10);
    s.setInput('L0', 50);
    expect(s.requestBody()).toMatchObject({ A0: Math.PI * 25, L0: 50 });
    s.setInput('A0', 78.54);
    expect(s.requestBody()).toMatchObject({ A0: 78.54 });
  });

  it('a work saved with the rounded A₀ opens as it was, and a size retyped as it is moves nothing', async () => {
    const kv = memory();
    const own = { mode: 'force_extension', x_col: 'e', y_col: 's', A0: 78.54, L0: 50, range: [20, 80], x2_col: null,
      shape: 'round', D: 10, width: null, thickness: null, Lc: null, R: null, Dg: null };
    kv.setItem('materialfit.works', JSON.stringify([{ id: 'w', title: '', savedAt: 0, view: -1,
      shared: { nu: 0.3, z_pct: null, alpha: null },
      specimens: ['a', 'b'].map((n) => ({ included: true, info: info(n), own })) }]));
    const s = new AppState(kv);
    await s.open('w');
    expect(s.averageBody()?.specimens.map((x) => x.A0)).toEqual([78.54, 78.54]);
    await s.show(0);
    s.setInput('D', 10); // "10" → "10,0"
    expect(s.inputs.range).toEqual([20, 80]);
    await s.show(AVERAGE);
    expect(s.mixed('A0')).toBe(false); // one exact, one rounded: the same area
    expect(s.inputs.A0).not.toBeNull();
  });

  it('a size changes the E range only when A₀ moves in a force–extension test', async () => {
    const s = await opened(info('a', { mode_guess: 'stress_strain' }));
    s.inputs.range = [1, 2];
    s.setInput('D', 10);
    expect(s.inputs.range).toEqual([1, 2]);
    s.setInput('mode', 'force_extension');
    s.inputs.range = [1, 2];
    s.setInput('Lc', 60);
    expect(s.inputs.range).toEqual([1, 2]);
    s.setInput('D', 11);
    expect(s.inputs.range).toBeNull();
  });

  it('A₀ and L₀ change the E range only in a force–extension test', async () => {
    const s = await opened(info('a', { mode_guess: 'stress_strain' }));
    for (const [k, v] of [['L0', 50], ['A0', 80]] as const) {
      s.inputs.range = [20, 80];
      s.setInput(k, v);
      expect(s.inputs.range).toEqual([20, 80]);
    }
    s.setInput('mode', 'force_extension');
    for (const [k, v] of [['L0', 40], ['A0', 70]] as const) {
      s.inputs.range = [20, 80];
      s.setInput(k, v);
      expect(s.inputs.range).toBeNull();
    }
  });

  it('a new file starts with empty sizes', async () => {
    const s = await opened();
    s.setInput('D', 10);
    s.setInput('shape', 'flat');
    m(api.load).mockResolvedValueOnce(info('b'));
    await s.loadFile(file);
    expect(s.specimenBody()).toEqual({ shape: 'round', D: null, width: null, thickness: null, L0: null, Lc: null, R: null, Dg: null });
  });
});

/** two specimens loaded together */
async function two(): Promise<AppState> {
  const s = new AppState(null);
  m(api.load).mockResolvedValueOnce(info('a')).mockResolvedValueOnce(info('b'));
  await s.loadFiles([new File(['x'], 'a.csv'), new File(['x'], 'b.csv')]);
  return s;
}
async function size(s: AppState, view: number, values: Record<string, unknown>) {
  await s.show(view);
  for (const [k, v] of Object.entries(values)) s.setInput(k as 'D', v as number);
  await vi.advanceTimersByTimeAsync(DEBOUNCE_MS);
}

describe('average', () => {
  it('the model gets the mean of each size; a size missing from any specimen is not sent', async () => {
    const s = await two();
    await size(s, 0, { D: 10, L0: 50, R: 12 });
    await size(s, 1, { D: 11, L0: 52 });
    await s.show(AVERAGE);
    expect(s.specimenBody()).toMatchObject({ shape: 'round', D: 10.5, L0: 51, R: null });
    expect(s.inputs.D).toBeNull(); // the screen shows "farklı"
    expect(s.mixed('D')).toBe(true);
    await s.toggle(1); // only included specimens count
    expect(s.specimenBody()).toMatchObject({ D: 10, L0: 50, R: 12 });
  });

  it('mixed shapes send no sizes', async () => {
    const s = await two();
    await size(s, 0, { D: 10 });
    await size(s, 1, { shape: 'flat', width: 12, thickness: 3 });
    await s.show(AVERAGE);
    expect(s.specimenBody()).toBeNull();
  });

  it('a size typed on the average screen goes to every specimen, A₀ from each one’s own sizes', async () => {
    const s = await two();
    await size(s, 0, { shape: 'flat', thickness: 2 });
    await size(s, 1, { shape: 'flat', thickness: 3 });
    await s.show(AVERAGE);
    s.setInput('width', 10);
    expect(s.specimens.map((x) => x.own.A0)).toEqual([20, 30]);
    expect(s.inputs.A0).toBeNull();
    s.setInput('thickness', 4);
    expect(s.inputs.A0).toBe(40);
  });

  it('on the average screen A₀ and L₀ keep the E ranges of stress–strain specimens only', async () => {
    const s = await two();
    await size(s, 0, { mode: 'stress_strain', range: [20, 80] });
    await size(s, 1, { range: [30, 90] });
    await s.show(AVERAGE);
    s.setInput('L0', 50);
    s.setInput('A0', 80);
    expect(s.specimens.map((x) => x.own.range)).toEqual([[20, 80], null]);
  });

  it('a size typed for one specimen of a force–extension group drops that specimen’s E range', async () => {
    const s = await two();
    await size(s, 1, { range: [30, 90] });
    s.setInput('D', 10);
    expect(s.specimens[1].own.range).toBeNull();
  });

  it('a shape change clears the grip size of the specimens whose shape changes', async () => {
    const s = await two();
    await size(s, 0, { Dg: 20 });
    await size(s, 1, { shape: 'flat', Dg: 30 });
    await s.show(AVERAGE);
    s.setInput('shape', 'flat');
    expect(s.specimens.map((x) => x.own.Dg)).toEqual([null, 30]);
    await s.show(1);
    s.setInput('shape', 'flat'); // the same button again
    expect(s.inputs.Dg).toBe(30);
    s.setInput('shape', 'round');
    expect(s.inputs.Dg).toBeNull();
    expect(s.specimens[1].own.Dg).toBeNull();
  });
});

describe('Numune ekle', () => {
  const flat = { shape: 'flat', width: 12, thickness: 3, L0: 50, Lc: 60, R: 10, Dg: 20 } as const;
  /** one open flat specimen with every size, then one file added to it */
  async function added(over: Partial<api.LoadInfo>, mode: api.Mode = 'force_extension', sizes: Record<string, unknown> = flat) {
    const s = await opened(info('a', { mode_guess: mode }));
    for (const [k, v] of Object.entries(sizes)) s.setInput(k as 'D', v as number);
    m(api.load).mockResolvedValueOnce(info('b', { mode_guess: mode, ...over }));
    await s.addFiles([file]);
    return s.specimens[1].own;
  }
  const none = { D: null, width: null, thickness: null, Lc: null, R: null, Dg: null };

  it('the added file’s own header values win, and its sizes start empty; the shared shape comes over', async () => {
    const own = await added({ defaults: { A0: 19, L0: 25 }, defaults_from_file: true });
    expect(own).toMatchObject({ ...none, shape: 'flat', A0: 19, L0: 25 });
  });

  it('stress–strain: only the shared shape is copied, no size', async () => {
    expect(await added({}, 'stress_strain')).toMatchObject({ ...none, shape: 'flat', A0: null, L0: null });
    expect(await added({ defaults: { A0: null, L0: 25 } }, 'stress_strain')).toMatchObject({ ...none, shape: 'flat', A0: null, L0: 25 });
  });

  it('specimens of different shapes hand none over', async () => {
    const s = await two();
    await size(s, 0, { shape: 'flat' });
    await s.show(AVERAGE);
    m(api.load).mockResolvedValueOnce(info('c'));
    await s.addFiles([file]);
    expect(s.specimens[2].own.shape).toBe('round'); // the default
  });

  it('force–extension: L₀ and the whole shape/size/A₀ group come from the open specimens, never Lc, R or grip', async () => {
    expect(await added({})).toMatchObject({ shape: 'flat', width: 12, thickness: 3, D: null, A0: 36, L0: 50, Lc: null, R: null, Dg: null });
  });

  it('force–extension: L₀ only in the header keeps the group; a typed A₀ comes with its shape', async () => {
    expect(await added({ defaults: { A0: null, L0: 25 } })).toMatchObject({ shape: 'flat', width: 12, A0: 36, L0: 25 });
    expect(await added({}, 'force_extension', { A0: 80, L0: 50 })).toMatchObject({ ...none, A0: 80, L0: 50 });
  });

  it('force–extension: specimens that differ hand over only what they share', async () => {
    const s = await two();
    await size(s, 0, { D: 10, L0: 50 });
    await size(s, 1, { D: 11, L0: 50 });
    await s.show(AVERAGE);
    m(api.load).mockResolvedValueOnce(info('c'));
    await s.addFiles([file]);
    expect(s.specimens[2].own).toMatchObject({ D: null, A0: null, shape: 'round', L0: 50 });
  });
});

describe('saved works', () => {
  it('sizes are saved with the work and come back', async () => {
    const kv = memory();
    const s = await opened(info('a'), kv);
    s.setInput('shape', 'flat');
    s.setInput('width', 12);
    s.setInput('Dg', 20);
    await vi.advanceTimersByTimeAsync(DEBOUNCE_MS);
    const again = new AppState(kv);
    await again.restore();
    expect(again.inputs).toMatchObject({ shape: 'flat', width: 12, Dg: 20 });
  });

  it('a work saved before the sizes existed opens cleanly', async () => {
    const kv = memory();
    kv.setItem('materialfit.works', JSON.stringify([{ id: 'w', title: '', savedAt: 0, view: -1,
      shared: { nu: 0.3, z_pct: null, alpha: null },
      specimens: [{ included: true, info: info('a'),
        own: { mode: 'force_extension', x_col: 'e', y_col: 's', A0: 80, L0: 50, range: null, x2_col: null } }] }]));
    const s = new AppState(kv);
    await s.open('w');
    expect(s.requestBody()).toMatchObject({ A0: 80, L0: 50 });
    expect(s.specimenBody()).toEqual({ shape: 'round', D: null, width: null, thickness: null, L0: 50, Lc: null, R: null, Dg: null });
  });
});

describe('Workbench table', () => {
  it('is a work: E, ν and sizes are saved, listed and restored without any analysis', async () => {
    const kv = memory();
    const s = new AppState(kv);
    await s.loadTable(file);
    expect(s.hasWork && s.table?.rows.length).toBe(2);
    s.setTableE(70.2);
    s.setInput('nu', 0.33);
    s.setInput('D', 10);
    await vi.advanceTimersByTimeAsync(DEBOUNCE_MS);
    expect(s.pending).toBe(false);
    expect(m(api.analyze)).not.toHaveBeenCalled();
    expect(workLabel(listWorks(kv)[0])).toEqual({ title: 'al.csv', sub: 'Workbench tablosu' });
    const again = new AppState(kv);
    await again.restore();
    expect(m(api.getTable)).toHaveBeenCalledWith('t1');
    expect(again.table?.name).toBe('al.csv');
    expect(again.tableE).toBe(70.2);
    expect(again.inputs).toMatchObject({ nu: 0.33, D: 10, A0: Math.PI * 25 });
    expect(m(api.analyze)).not.toHaveBeenCalled();
  });

  it('a table that could not be read on start stays in the list; by hand it says why', async () => {
    const kv = memory();
    await new AppState(kv).loadTable(file);
    m(api.getTable).mockRejectedValue(new api.ApiError('Dosya okunamadı.', 'read', 422));
    const again = new AppState(kv);
    await again.restore();
    expect(again.hasWork || again.error || again.notice).toBeFalsy();
    await again.open(again.recent[0].id);
    expect(again.error?.field).toBe('read');
    expect(again.busy).toBe(false);
    expect(listWorks(kv)).toHaveLength(1);
    m(api.getTable).mockResolvedValue(table);
    const later = new AppState(kv);
    await later.restore();
    expect(later.table?.name).toBe('al.csv');
  });

  it('a table whose file is gone leaves the list only when it is opened by hand', async () => {
    const kv = memory();
    await new AppState(kv).loadTable(file);
    m(api.getTable).mockRejectedValueOnce(new api.ApiError('Dosya bulunamadı, tekrar yükle.', 'file', 422));
    const again = new AppState(kv);
    await again.restore();
    expect(again.hasWork).toBe(false);
    expect(listWorks(kv)).toHaveLength(1);
    m(api.getTable).mockRejectedValueOnce(new api.ApiError('Dosya bulunamadı, tekrar yükle.', 'file', 422));
    await again.open(again.recent[0].id);
    expect(listWorks(kv)).toEqual([]);
    expect(again.notice).toContain('al.csv');
  });

  it('a bad table says why and changes nothing; a test file replaces a table', async () => {
    const s = new AppState(null);
    m(api.loadTable).mockRejectedValueOnce(new api.ApiError('CSV başlıkları eksik', 'file', 422));
    await s.loadTable(file);
    expect(s.hasWork).toBe(false);
    expect(s.error?.field).toBe('file');
    await s.loadTable(file);
    m(api.load).mockResolvedValueOnce(info('b'));
    await s.loadFile(file);
    expect(s.table).toBeNull();
    s.reset();
    expect(s.hasWork).toBe(false);
  });
});
