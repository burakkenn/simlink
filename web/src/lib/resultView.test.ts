/** The one selected case, colour kind and curve position of the result, and the 3D file that belongs to them. */
import { beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('./api', async (orig) => ({ ...(await orig<typeof import('./api')>()), runScene: vi.fn() }));
vi.mock('../stage/result', () => ({ decodeScene: (f: { bad?: boolean }) => { if (f.bad) throw new Error('x'); return f; } }));
vi.mock('./theme', () => ({ saveStep: vi.fn() }));

import * as api from './api';
import { AppState } from './store.svelte';

const runScene = api.runScene as unknown as ReturnType<typeof vi.fn>;
const row = (d: number, over: Partial<api.CaseRow> = {}) => ({ params: { d }, status: 'tamam', outputs: { F_max: 1, curve: [[0, 0], [1, 1], [2, 2]] }, flags: [],
  scene: `case_00${d}_scene.json`, mesh_level: 1, pictures: { vonmises: 'a.png', deform: 'b.png' }, ...over }) as unknown as api.CaseRow;
const job = (folder: string, rows: api.CaseRow[]) => ({ state: 'bitti', i: 1, n: rows.length, rows, folder, error: null, template: 'notched', stopping: false }) as api.JobStatus;

function shown(rows = [row(1), row(2), row(3)]): AppState {
  const s = new AppState();
  s.templateKey = 'notched';
  s.job = job('A', rows);
  s.view = 'result';
  return s;
}
/** a request that answers when told to */
function held() {
  const all: { name: string; signal: AbortSignal; ok: (v: unknown) => void; no: () => void }[] = [];
  runScene.mockImplementation((name: string, _f: string, _v: number, signal: AbortSignal) =>
    new Promise((ok, no) => all.push({ name, signal, ok, no: () => no(new Error('x')) })));
  return all;
}
beforeEach(() => { runScene.mockReset(); });

describe('selection', () => {
  it('starts with the first solved case', () => {
    expect(shown().look.i).toBe(0);
    expect(shown([row(1, { status: 'geçersiz', outputs: {} }), row(2)]).look.i).toBe(1);
    expect(shown([row(1, { status: 'hata', outputs: {} })]).look.i).toBe(0);
  });
  it('case, kind and cut survive the way to the sizes and back, and a refined mesh', () => {
    const s = shown();
    s.look.i = 2; s.look.kind = 'deform'; s.look.cut = true;
    s.show('sizes');
    s.show('result');
    s.job = job('A', [row(1), row(2), row(3, { mesh_level: 2 })]);
    expect([s.look.i, s.look.kind, s.look.cut, s.look.row?.params.d]).toEqual([2, 'deform', true, 3]);
  });
  it('a new run starts afresh', () => {
    const s = shown();
    s.look.i = 2; s.look.kind = 'deform'; s.look.cut = true; s.look.pos = 1;
    s.job = job('B', [row(1), row(2), row(3)]);
    expect([s.look.i, s.look.kind, s.look.cut, s.look.pos]).toEqual([0, 'vonmises', false, null]);
  });
  it('another case or a finer mesh puts the scrubber back to the end', () => {
    const s = shown();
    s.look.pos = 1;
    expect(s.look.pos).toBe(1);
    s.look.i = 1;
    expect(s.look.pos).toBeNull();
    s.look.pos = 1;
    s.job = job('A', [row(1), row(2, { mesh_level: 2 }), row(3)]);
    expect(s.look.pos).toBeNull();
  });
  it('the run of another specimen shows nothing', () => {
    const s = shown();
    s.templateKey = 'plate';
    expect([s.rows, s.look.row]).toEqual([[], null]);
  });
});

describe('the 3D file', () => {
  it('is asked for once, with the mesh in the address, not again for the scrubber', async () => {
    runScene.mockResolvedValue({ kinds: ['vonmises'] });
    const s = shown();
    await s.look.load();
    expect(runScene).toHaveBeenCalledWith('case_001_scene.json', 'A', 1, expect.any(AbortSignal));
    expect(s.look.sceneState).toBe('ready');
    s.look.pos = 1; s.look.kind = 'deform';
    await s.look.load();
    expect(runScene).toHaveBeenCalledTimes(1);
    s.job = job('A', [row(1, { mesh_level: 2 }), row(2), row(3)]);
    expect([s.look.scene, s.look.sceneState]).toEqual([null, 'loading']); // at once: the old mesh's colours are gone
    await s.look.load();
    expect(runScene).toHaveBeenLastCalledWith('case_001_scene.json', 'A', 2, expect.any(AbortSignal));
  });
  it('a late file never lands on another case', async () => {
    const all = held(), s = shown();
    const first = s.look.load();
    s.look.i = 1;
    const second = s.look.load();
    expect(all[0].signal.aborted).toBe(true);
    all[1].ok({ of: 2 });
    await second;
    all[0].ok({ of: 1 });
    await first;
    expect([s.look.scene, s.look.sceneState]).toEqual([{ of: 2 }, 'ready']);
  });
  it('nor on another run, and a late failure does not spoil the new one', async () => {
    const all = held(), s = shown();
    const first = s.look.load();
    s.job = job('B', [row(1)]);
    const second = s.look.load();
    all[1].ok({ of: 'B' });
    await second;
    all[0].no();
    await first;
    expect([s.look.scene, s.look.sceneState]).toEqual([{ of: 'B' }, 'ready']);
  });
  it('fails for a missing or broken file, and tries again when asked again', async () => {
    const s = shown();
    runScene.mockResolvedValueOnce({ bad: true });
    await s.look.load();
    expect([s.look.scene, s.look.sceneState]).toEqual([null, 'failed']);
    runScene.mockResolvedValueOnce({});
    await s.look.load();
    expect(s.look.sceneState).toBe('ready');
  });
  it('a case from before the 3D view asks for nothing', async () => {
    const s = shown([row(1, { scene: null })]);
    await s.look.load();
    expect(runScene).not.toHaveBeenCalled();
    expect([s.look.sceneState, s.look.kinds]).toEqual(['none', ['vonmises', 'deform']]);
  });
});

describe('why a 3D file did not open', () => {
  it('is in the console; a request that was dropped is not', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const asked = held(), s = shown();
    void s.look.load();
    s.look.i = 1;
    const second = s.look.load();
    asked[0].no();
    asked[1].no();
    await second;
    expect(s.look.sceneState).toBe('failed');
    expect(warn).toHaveBeenCalledTimes(1);
    expect(warn.mock.calls[0].map(String).join(' ')).toMatch(/case_002_scene\.json.*x/);
    warn.mockRestore();
  });
});
