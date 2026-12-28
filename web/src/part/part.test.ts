import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { Beyond, Face, PartRow, PartStatus, PartView } from './api';
import { boxesOf, groupOf, GROUPS, materialOf, NOTHING, otherTest, TEST, wrong } from './material';
import { arrows, decodePart, onStage, spots, weightArrow } from './shape';
import { PartState } from './store.svelte';
import { carries, faceName, partJobText, sayBeyond, sayPart, saySweep, totalText, weightText } from './words';
import type { Scene3D } from '../stage/result';

const b64 = (a: ArrayBufferView) => Buffer.from(a.buffer, a.byteOffset, a.byteLength).toString('base64');
const face = (id: number, normal: number[] | null, center: number[], over: Partial<Face> = {}): Face =>
  ({ id, tags: [id], kind: normal ? 'plane' : 'hole', dims: [20, 10], area: 200, normal, center, ...over });
/** two faces of a box 20 × 10 × 30 that stands at (5, 5, 0): the bottom and the top */
const view: PartView = {
  id: 'a', name: 'kutu.step', size: [20, 10, 30], low: [5, 5, 0], volume: 6000, area: 2200,
  faces: [face(1, [0, 0, -1], [15, 10, 0]), face(2, [0, 0, 1], [15, 10, 30]), face(3, null, [15, 10, 15])],
  points: b64(new Float32Array([5, 5, 0, 25, 5, 0, 25, 15, 0, 5, 15, 0, 5, 5, 30, 25, 5, 30, 25, 15, 30, 5, 15, 30])),
  tris: b64(new Uint32Array([0, 2, 1, 0, 3, 2, 4, 5, 6, 4, 6, 7])), tri_face: b64(new Uint32Array([1, 1, 2, 2])),
};
const row = (over: Partial<PartRow> = {}, say = {}): PartRow => ({
  params: {}, status: 'tamam', outputs: { s_watch: 138, s_edge: 200, u_max: 0.1 }, reference: null, ref_error_pct: null, mesh_change_pct: 1, flags: [], message: '',
  scene: 'case_001_scene.json', mesh_level: 1,
  say: { code: 'holds', factor: 2, yield: 276, settled: true, edge_higher: false, all_near: false, large: false, ...say }, ...over });

describe('the shape', () => {
  const s = decodePart(view);
  it('stands upright with its middle at the origin', () => {
    expect(s.half).toEqual([10, 15, 5]);
    const top = Array.from(s.position).filter((_, i) => i % 3 === 1 && s.pointFace[(i - 1) / 3] === 2);
    expect(new Set(top)).toEqual(new Set([15]));
    expect(s.pointFace.length).toBe(8);
    const [spot] = spots(s, view.faces[1], 1);
    expect(spot.at.toArray().map((v) => v + 0)).toEqual([0, 15, 0]);
    expect(spot.normal.y).toBeCloseTo(1); // still facing out
  });
  it('draws a pushing arrow outside, ending at the face, and a pulling one starting there', () => {
    const [push] = arrows(s, view.faces[1], { unit: 'N', dir: 'n', sign: 1 }), [pull] = arrows(s, view.faces[1], { unit: 'N', dir: 'Z', sign: 1 });
    expect(push.dir.y).toBeCloseTo(-1);
    expect(push.tip.y).toBeCloseTo(15);
    expect(pull.dir.y).toBeCloseTo(1);
    expect(pull.tip.y).toBeCloseTo(15 + pull.long);
    const [along] = arrows(s, view.faces[1], { unit: 'N', dir: 'Y', sign: 1 });
    expect(along.dir.z).toBeCloseTo(-1); // y of the file goes into the screen
    expect(arrows(s, view.faces[1], { unit: 'MPa', dir: 'n', sign: 1 }).length).toBeGreaterThan(1);
  });
  it('turns the result with the part and enlarges what is too small to see', () => {
    const scene: Scene3D = { shape: 'solid', thickness: null, points: new Float32Array([15, 10, 30, 15, 10, 0]), tris: new Uint32Array(), edges: new Uint32Array(),
      kinds: ['vonmises', 'deform'], max: { vonmises: 9, deform: 0.01 }, exaggeration: 1,
      frames: [{ i: 0, u: new Float32Array([0, 0, 0.01, 0, 0, 0]), values: { vonmises: new Float32Array([1, 9]), deform: new Float32Array([0.01, 0]) } }] };
    const r = onStage(scene, s);
    expect(r.points[1]).toBe(15);
    expect(r.frames[0].u[1]).toBeCloseTo(0.01);
    expect(r.peak.vonmises).toEqual({ point: 1, value: 9 });
    expect(r.exaggeration * 0.01).toBeCloseTo(0.05 * s.diagonal);
    expect(scene.points[0]).toBe(15); // the decoded one is not touched
    const frame = (i: number, u: number) => ({ i, u: new Float32Array([0, 0, u, 0, 0, 0]), values: { vonmises: new Float32Array([u, 0]), deform: new Float32Array([u, 0]) } });
    const loop = onStage({ ...scene, frames: [frame(50, 0.01), frame(100, 0.02), frame(200, 0.005)] }, s);
    expect(loop.exaggeration * 0.02).toBeCloseTo(0.05 * s.diagonal); // the whole load sets the size, not what is left of it
    expect(loop.frames.map((f) => f.u[1])).toEqual([0.01, 0.02, 0.005].map(Math.fround));
  });
});

describe('the material', () => {
  it('needs E and ν only', () => {
    expect(materialOf(NOTHING)).toBeNull();
    expect(materialOf({ from: null, own: true, text: { E: '70', nu: '0,33', sy: '', rho: '' } })).toEqual({ E: 70000, nu: 0.33, sy: null, rho: null, name: '' });
    expect([wrong('E', '0,5'), wrong('nu', '0,5'), wrong('nu', '0'), wrong('sy', '-1'), wrong('sy', ''), wrong('rho', 'x'), wrong('E', '')])
      .toEqual(['range', 'range', '', 'range', '', 'number', 'empty']);
  });
  it('comes back as it was', () => {
    const boxes = boxesOf({ E: 113800, nu: 0.342, sy: 880, rho: 4.43, name: 'Ti-6Al-4V' }, true);
    expect(boxes).toEqual({ from: 'Ti-6Al-4V', own: false, text: { E: '113,8', nu: '0,342', sy: '880', rho: '4,43' } });
    expect(boxesOf({ E: 113800, nu: 0.342, sy: 900, rho: 4.43, name: 'Ti-6Al-4V' }, true).own).toBe(true);
  });
  it('is ready in groups, each with its condition and source', () => {
    const all = GROUPS.flatMap(([, list]) => list);
    expect(all).toHaveLength(16);
    expect(new Set(all.map((m) => m.name)).size).toBe(16);
    for (const m of all) {
      expect(m.note, m.name).toMatch(/[Kk]aynak: \S/);
      if (m.short) expect(m.name).toContain(m.short); // the name that is read out holds the one on the screen
      const [E, nu, sy, rho] = m.values, boxes = boxesOf({ E: E * 1000, nu, sy, rho, name: m.name }, true);
      expect(boxes, m.name).toMatchObject({ from: m.name, own: false });
      expect(materialOf(boxes), m.name).toEqual({ E: Number((E * 1000).toPrecision(9)), nu, sy, rho, name: m.name });
      // a metal: E/ρ of the usual size, the yield strain below 1 %
      expect(E / rho, m.name).toBeGreaterThan(10); expect(E / rho, m.name).toBeLessThan(28); expect(sy / E / 1000, m.name).toBeLessThan(0.01);
    }
    expect([groupOf('Al 7075-T6'), groupOf('Çekme testim'), groupOf(null)]).toEqual(['Alüminyum', 'Çelik', 'Çelik']);
  });
});

describe('what comes back from a run', () => {
  it('keeps every digit', () => {
    const m = { E: 206842.7, nu: 0.33333333, sy: 251.23456, rho: null, name: '' };
    expect(materialOf(boxesOf(m, true))).toEqual(m);
  });
  it('knows a tensile test that is no longer the loaded one', () => {
    const test = { E: 68912.345678, nu: 0.33, yield_stress: 276.123456 }, m = boxesOf({ E: 68912.3, nu: 0.33, sy: 276.123, rho: null, name: TEST }, true);
    m.own = false;
    expect(otherTest(m, test)).toBe(false);
    expect(otherTest(m, { ...test, E: 70000 })).toBe(true);
    expect(otherTest(m, null)).toBe(true);
    expect(otherTest({ ...m, own: true }, null)).toBe(false);
  });
});

describe('the words', () => {
  it('never call it safe when the result does not say so', () => {
    expect(sayPart(row())!.main).toBe('Dayanıyor: en yüksek gerilme, akmanın %50 kadarı.');
    for (const code of ['no_yield', 'over', 'sharp', 'rough'] as const) expect(sayPart(row({}, { code, factor: null }))!.main).not.toContain('Dayanıyor');
    expect(sayPart(row({}, { code: 'edge', edge_higher: true }))!.warn).toEqual([]);
    expect(sayPart(row({}, { edge_higher: true, large: true, all_near: true }))!.warn).toHaveLength(3);
    expect(sayPart(row({}, { code: 'no_yield', yield: null, settled: false }))!.warn).toEqual(['Ağ yetersiz: gerilme yaklaşık.']);
  });
  it('tell of a part that buckles', () => {
    const close = sayPart(row({}, { code: 'close', factor: 1.393, buckle: 1.393, buckle_ok: true, by_buckle: true }))!;
    expect(close).toMatchObject({ main: 'Dayanıyor, ama pay az: yük 1,39 katına çıkarsa parça burkulur (yana kaçıp çöker).', bad: false, amber: true });
    expect(close.warn).toHaveLength(1);
    expect(sayPart(row({}, { code: 'bent', factor: 0.6, buckle: 0.6 }))).toMatchObject({ main: 'Dayanmıyor: parça bu yükte burkulur (yana kaçıp çöker).', bad: true });
    expect(sayPart(row({}, { code: 'over', buckle: 0.6 }))!.warn).toEqual(['Parça bu yükte ayrıca burkulur (yana kaçıp çöker).']);
    expect(sayPart(row({}, { code: 'rough', buckle: 2 }))!.warn).toEqual(['Yük 2 katına çıkarsa parça burkulur (yana kaçıp çöker).']);
    expect(sayPart(row({}, { buckle: 9 }))!.warn).toEqual([]);
    expect(sayPart(row({}, { buckle: null, buckle_ok: false }))!.warn[0]).toContain('Burkulma hesaplanamadı');
    expect(saySweep(['close', 'bent', 'holds'], 3)).toMatchObject({ main: '3 ölçünün 2 tanesi dayanıyor.', warn: [] });
  });
  it('tell of an inner corner without a rounding, and of Parça doktoru only where it can round it', () => {
    const said = (corner: 'flat' | 'round', doctor: boolean) => sayPart(row({}, { corner }), doctor)!.warn;
    expect(said('flat', true)[0]).toMatch(/iç köşe var.*Parça doktoru dener\.$/);
    for (const w of [said('round', true), said('flat', false)]) expect(w[0]).toMatch(/yüksek olabilir\.$/);
  });
  it('name the faces', () => {
    expect(faceName(view.faces[0])).toBe('Düz yüzey 20 × 10 mm');
    expect(faceName(face(4, null, [0, 0, 0], { dims: [8.5] }))).toBe('Delik Ø8,5 mm');
  });
});

describe('beyond yield', () => {
  const b: Beyond = { code: 'yields', limit: 1.3125, limit_by: 'collapse', limit_tried: 4, share: 1, u_max: 0.6, u_left: 0.03, strain: 0.0025, yielded_pct: 1.3, settled: true, curve: false, strain_limit: 0.05, large: false, edge: false, top: 100 };
  it('never promises more than was found', () => {
    expect([1.3125, 1.19, 1, 0.999, 0.837, null].map((limit) => carries({ ...b, limit }))).toEqual(['1,3 kat', '1,1 kat', '1 kat', '0,99 kat', '0,83 kat', '4 kattan fazla']);
  });
  it('says whether it carries, and what the margin means', () => {
    expect(sayBeyond(b)).toMatchObject({ bad: false, amber: true, warn: [], main: 'Parça yer yer kalıcı şekil değiştiriyor, ama yükü taşıyor.', limit: 'Taşıma payı: yük bu katına çıkınca parça çöker' });
    const broken = sayBeyond({ ...b, code: 'breaks', limit: 0.837, settled: false });
    expect(broken).toMatchObject({ bad: true, warn: [], main: 'Parça bu yükü taşımıyor: yükün %83 kadarına gelince çöküyor.' });
    expect(sayBeyond({ ...b, limit_by: 'strain' }).limit).toContain('%5’ten');
    expect(sayBeyond({ ...b, settled: false, large: true }).warn).toHaveLength(2);
    expect(sayBeyond(b, true).warn).toEqual([expect.stringContaining('burkulabilir')]);
    expect(sayBeyond({ ...b, edge: true }).warn[0]).toContain('kenarında');
    expect(carries({ ...b, limit: 2.38, limit_by: null })).toBe('en az 2,3 kat');
    expect(sayBeyond({ ...b, curve: true }).note).toContain('çekme testindeki');
  });
  it('names its stages', () => {
    const at = (stage: PartStatus['stage']) => partJobText({ state: 'çözülüyor', mode: 'beyond', stage, stopping: false } as PartStatus);
    expect(new Set([at('load'), at('release'), at('limit')]).size).toBe(3);
  });
});

describe('forces in words', () => {
  it('say what a pressure comes to', () => {
    expect(totalText({ ...view.faces[0], area: 1138 }, 0.4)).toBe('= 455 N, yaklaşık 46,4 kg');
    expect(totalText(face(4, null, [0, 0, 0], { area: 100 }), 2)).toBe('Yüzeye yayılan toplam: 200 N');
    expect([weightText(415), weightText(null)]).toEqual(['415 g, 4,07 N', '']);
  });
  it('the weight hangs outside the part', () => {
    const s = decodePart(view), a = weightArrow(s, { dir: 'Z', sign: -1 });
    expect(a.dir.toArray().map((v) => v + 0)).toEqual([0, -1, 0]);
    expect(a.tip.y + a.long).toBeCloseTo(-s.half[1]);
  });
});

describe('the store', () => {
  let answers: Record<string, unknown>, posted: Record<string, any>;
  beforeEach(() => {
    posted = {};
    answers = { '/api/part/open': view, '/api/part/view/a': view, '/api/part/view/b': { ...view, id: 'b' } };
    vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
      if (typeof init?.body === 'string') posted[url] = JSON.parse(init.body);
      return url in answers ? Response.json(answers[url]) : Response.json({ error: { message: 'yok', field: 'part' } }, { status: 404 });
    });
    vi.useFakeTimers();
  });
  afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });
  const ready = async () => {
    const p = new PartState();
    await p.open(new File([], 'kutu.step'));
    p.tap(1);
    p.tool = 'load';
    p.tap(2);
    p.choose('Al 6061-T6', null);
    return p;
  };
  const solved = (p: PartState, over: Partial<PartStatus> = {}): PartStatus => ({ state: 'bitti', i: 1, n: 1, rows: [row()], folder: 'C:/runs/x_part', error: null, template: 'part',
    stopping: false, part: { id: 'a', name: 'kutu.step', setup: p.setup!, thickness: 5 }, ...over });

  it('asks for what is missing, in order', async () => {
    const p = new PartState();
    await p.open(new File([], 'kutu.step'));
    expect(p.screen).toBe('setup');
    expect(p.missing).toBe('material');
    p.choose('Al 6061-T6', null);
    expect(p.missing).toBe('fix');
    p.tap(1);
    expect(p.missing).toBe('load');
    p.tool = 'load';
    p.tap(1);
    expect([p.hint, p.loads.length]).toEqual(['fixed', 0]); // a face is never both
    p.tap(2);
    expect(p.missing).toBeNull();
    for (const text of ['', '0', '-5', 'x']) { p.setLoad(2, { text }); expect(p.missing).toBe('value'); }
    p.setLoad(2, { text: '12,5' });
    expect(p.setup!.loads).toEqual([{ face: 2, value: 12.5, unit: 'N', dir: 'n', sign: 1 }]);
    expect(p.mass).toBeCloseTo(16.2);
  });
  it('its own weight can be the only load, and needs a density', async () => {
    const p = await ready();
    p.loads = [];
    expect(p.missing).toBe('load');
    p.weight = { dir: 'Z', sign: -1 };
    expect(p.missing).toBeNull();
    expect(p.setup!.weight).toEqual({ dir: 'Z', sign: -1 });
    p.type('rho', '');
    expect(p.missing).toBe('density');
  });
  it('keeps directions possible', async () => {
    const p = await ready();
    p.setLoad(2, { dir: 'X' });
    p.setLoad(2, { unit: 'MPa' });
    expect(p.loads[0]).toMatchObject({ unit: 'MPa', dir: 'n', text: '1', sign: 1 });
    p.tap(3); // a hole takes no force square to it
    expect(p.loads[1]).toMatchObject({ dir: 'Z', sign: -1 });
    p.setLoad(3, { unit: 'MPa' });
    p.setLoad(3, { unit: 'N' });
    expect(p.loads[1].dir).toBe('Z');
  });
  it('goes to the result when it is ready and hides it when something is changed', async () => {
    const p = await ready();
    answers['/api/part/run'] = solved(p, { state: 'çözülüyor', rows: [] });
    await p.run();
    expect(posted['/api/part/run']).toMatchObject({ id: 'a', fixed: [1], material: { E: 68900 } });
    expect(p.busy).toBe(true);
    p.tap(3);
    expect(p.loads).toHaveLength(1); // nothing changes while it is solved
    answers['/api/part/run'] = solved(p);
    await vi.advanceTimersByTimeAsync(600);
    expect(p.screen).toBe('result');
    p.go('setup');
    p.setLoad(2, { text: '600' });
    expect(p.row).toBeNull();
    p.setLoad(2, { text: '500' });
    expect(p.row).not.toBeNull();
  });
  it('marks a displacement that still moves, and drops the old colours when the new 3D file is missing', async () => {
    const p = await ready();
    const mesh = (u: number[]) => u.map((u_max, level) => ({ level, n_elem: 1, value: 100, local: { u_max } })) as never;
    answers['/api/part/run'] = solved(p, { rows: [row({ mesh: mesh([1, 1.01]) })] });
    await p.refresh();
    expect(p.moving).toEqual({ stress: false, shift: false });
    p.scene = {} as never;
    answers['/api/part/run'] = solved(p, { rows: [row({ mesh: mesh([1, 1.05]), scene: null })] });
    await p.refresh();
    expect(p.moving.shift).toBe(true);
    await p.loadScene();
    expect([p.scene, p.sceneState]).toEqual([null, 'none']);
  });
  it('does not pull the user away from another screen', async () => {
    const p = await ready();
    answers['/api/part/run'] = solved(p, { state: 'çözülüyor', rows: [] });
    await p.run();
    p.go('pick');
    answers['/api/part/run'] = solved(p);
    await vi.advanceTimersByTimeAsync(600);
    expect(p.screen).toBe('pick');
  });
  it('drops the faces and the result when another file is opened', async () => {
    const p = await ready();
    answers['/api/part/run'] = solved(p);
    await p.refresh();
    expect(p.row).not.toBeNull();
    answers['/api/part/open'] = { ...view, id: 'b', name: 'baska.step' };
    await p.open(new File([], 'baska.step'));
    expect([p.fixed, p.loads, p.row, p.scene, p.screen]).toEqual([[], [], null, null, 'setup']);
    expect(p.mat.from).toBe('Al 6061-T6'); // the material stays
  });
  it('opens an old run with its choices', async () => {
    const p = new PartState(), was = await ready();
    answers['/api/part/runs/open'] = solved(was, { part: { ...solved(was).part!, id: 'b' } });
    expect(await p.openRun('C:/runs/x_part')).toBeNull();
    expect([p.screen, p.bay, p.view!.id, p.fixed]).toEqual(['result', 'own', 'b', [1]]);
    delete answers['/api/part/runs/open'];
    expect(await p.openRun('C:/runs/y_part')).toBe('yok');
    expect(p.screen).toBe('result'); // what was there stays
  });
  it('says why a file was refused and stays where it is', async () => {
    const p = new PartState();
    delete answers['/api/part/open'];
    await p.open(new File([], 'x.step'));
    expect([p.error, p.screen, p.opening]).toEqual(['yok', 'pick', null]);
  });
});
