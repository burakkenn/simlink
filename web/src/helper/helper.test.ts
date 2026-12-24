import { beforeEach, describe, expect, it, vi } from 'vitest';
import { app } from '../lib/store.svelte';
import { doctor } from '../part/doctor.svelte';
import { part } from '../part/store.svelte';
import type { RawCard } from './api';
import { again, cardOf, found, putLoad, putMaterial } from './cards';
import { cut, noPaths, pieces, plain, screenNow } from './facts';
import { helper } from './helper.svelte';

const face = (id: number, kind = 'plane', normal: number[] | null = [0, 0, 1], area = id) => ({ id, tags: [id], kind, dims: [20, 10], area, normal, center: [1, 2, 3] });
const view = { id: 'p', name: 'gizli-dosya.step', size: [70, 50, 70], low: [0, 0, 0], volume: 1000, area: 600, faces: [face(1), face(2, 'hole', null), face(3)], points: '', tris: '', tri_face: '' };
const steel = { from: 'S235 çeliği', own: false, text: { E: '210', nu: '0,3', sy: '235', rho: '7,85' } };
const raw = (q: Partial<RawCard>): RawCard => ({ kind: 'none', goal: null, least: null, keep: [], face: null, value: null, unit: null, dir: null, sign: null, material: null, change: null, screen: null, ...q });
const row = { status: 'tamam', params: {}, outputs: { s_watch: 100, s_edge: null, u_max: 0.12 }, reference: null, ref_error_pct: null, mesh_change_pct: 1, flags: [], message: '', mesh_level: 1, mesh: [{ level: 0, n_elem: 1, value: 96 }, { level: 1, n_elem: 2, value: 100 }], say: { code: 'holds', factor: 2.35, yield: 235, settled: true, edge_higher: false, all_near: false, large: false } };
const change = (what: string) => ({ what, keys: ['f9'], face: 3, old: 6, new: 10, axis: [1, 0, 0] });
const tried = (s: number, volume: number, ...what: string[]) => ({ changes: what.map(change), sizes: {}, volume, s, u: 1, code: 'holds', factor: 1, settled: true, edge_higher: false });

/** a solved part that the doctor has looked at */
function solved(keep: string[] = []) {
  part.job = { state: 'bitti', folder: 'C:\\Users\\ali\\runs\\1', rows: [row], i: 1, n: 1, error: null, doctor: { stamp: 5, n: 1, s: 100 }, part: { id: 'p', name: view.name, setup: JSON.parse(JSON.stringify(part.setup)), thickness: 5 } } as never;
  doctor.file = { stamp: 5, yield: 235, weak: {}, before: tried(100, 1000), tries: [tried(80, 1010, 'round'), tried(110, 900, 'wall'), tried(101, 950, 'extent'), tried(82, 880, 'hole', 'wall'), tried(230, 700, 'extent')], left_out: 0, whole: true, seconds: 1, keep } as never;
}
beforeEach(() => {
  app.step = 'sim';
  Object.assign(part, { bay: 'own', screen: 'setup', view, file: view, fixed: [1], loads: [{ face: 2, text: '500', unit: 'N', dir: 'Z', sign: -1 }], mats: [structuredClone(steel)], weight: null, job: null });
  doctor.file = null;
});

describe('what is sent', () => {
  it('has the numbers of the screen, no file name and no folder', () => {
    solved();
    const now = screenNow(), said = JSON.stringify(now);
    expect(said).not.toMatch(/gizli|\.step|Users|ali|runs/);
    expect(now.facts.find((f) => f.id === 's')).toMatchObject({ value: '100 MPa', ansys: true });
    expect(now.facts.find((f) => f.id === 'sy')).toMatchObject({ value: '235 MPa', ansys: false });
    expect(now.faces!.map((f) => [f.id, f.held, f.loaded])).toEqual([[3, false, false], [2, false, true], [1, true, false]]);
    expect(now.can).toMatchObject({ plan: true, load: true, material: true, show: true });
    expect(new Set(now.facts.map((f) => f.id)).size).toBe(now.facts.length);
  });
  it('gives no result once something was changed', () => {
    solved();
    part.loads = [{ face: 2, text: '900', unit: 'N', dir: 'Z', sign: -1 }];
    const now = screenNow();
    expect(now.facts.some((f) => f.ansys)).toBe(false);
    expect(now.facts.some((f) => f.id === 'old')).toBe(true);
    expect(now.can.plan).toBe(false);
  });
  it('hides paths in an error', () => {
    expect(noPaths('C:\\Yeni Tasarım\\gizli braket.step açılamadı')).toBe('… açılamadı');
    expect(noPaths('gizli.STEP ve C:/a b/c d/e yok, 1,5 mm')).toBe('… ve … yok, 1,5 mm');
    expect(noPaths('Dosya C:\\Users\\ali\\a.db ve \\\\sunucu\\x açılamadı')).toBe('Dosya … ve … açılamadı');
  });
});

describe('the answer', () => {
  const facts = [{ id: 's', what: '', value: '100 MPa', ansys: true }, { id: 'sy', what: '', value: '235 MPa', ansys: false }];
  it('takes its numbers from the facts', () => {
    const p = pieces('En çok {{s}}.\n\nSınır {{ sy }}, {{yok}}', facts);
    expect(p).toEqual([[{ text: 'En çok ' }, { value: '100 MPa', ansys: true }, { text: '.' }], [{ text: 'Sınır ' }, { value: '235 MPa', ansys: false }, { text: ', ' }, { text: '?' }]]);
    expect(plain(p)).toBe('En çok 100 MPa.\n\nSınır 235 MPa, ?');
  });
  it('is written bit by bit, a number at once', () => {
    const p = pieces('En çok {{s}}.', facts);
    expect(plain(cut(p, 4))).toBe('En ç');
    expect(plain(cut(p, 8))).toBe('En çok 100 MPa');
    expect(cut(p, 99)).toEqual(p);
  });
});

describe('proposals', () => {
  it('a load in kilograms on the loaded face', () => {
    const card = cardOf(raw({ kind: 'load', value: 200, unit: 'kg', dir: 'Z', sign: -1 }))!;
    expect(card).toMatchObject({ kind: 'load', face: 2, others: 0, load: { text: '1961', unit: 'N', dir: 'Z', sign: -1 } });
    expect(part.loads[0].text).toBe('500');
    putLoad(card as never);
    expect(part.loads).toEqual([{ face: 2, text: '1961', unit: 'N', dir: 'Z', sign: -1 }]);
    expect(card.done).toMatch(/^Yük girildi/);
  });
  it.each([
    ['on a held face', { kind: 'load', value: 5, unit: 'N', face: 1 }], ['on no face', { kind: 'load', value: 5, unit: 'N', face: 77 }], ['square to a round face', { kind: 'load', value: 5, unit: 'N', dir: 'n' }],
    ['of nothing', { kind: 'load', value: 0, unit: 'N' }], ['without a unit', { kind: 'load', value: 5 }], ['an unknown material', { kind: 'material', material: 'Mithril' }], ['a change nobody tried', { kind: 'show', change: 1 }],
    ['a plan without a result', { kind: 'plan', goal: 'light' }], ['a screen that is not there', { kind: 'open', screen: 'doctor' }], ['nothing', {}],
  ] as [string, Partial<RawCard>][])('none %s', (_, q) => { expect(cardOf(raw(q))).toBeNull(); });
  it('is not used on a part that changed', () => {
    const card = cardOf(raw({ kind: 'load', value: 5, unit: 'N' }))!;
    part.fixed = [1, 2]; part.loads = [];
    putLoad(card as never);
    expect(part.loads).toEqual([]);
    expect(card.done).toMatch(/girilmedi/);
  });
  it('a material from the list', () => {
    putMaterial(cardOf(raw({ kind: 'material', material: 'Ti-6Al-4V' })) as never);
    expect(part.material).toMatchObject({ sy: 880, name: 'Ti-6Al-4V' });
  });
  it('a proposal for another part does nothing', () => {
    const card = cardOf(raw({ kind: 'material', material: 'Ti-6Al-4V' }))!;
    part.file = { ...view, id: 'q' } as never;
    putMaterial(card as never);
    expect(part.material!.sy).toBe(235);
    expect(card.done).toMatch(/seçilmedi/);
  });
  it('a plan shows only what keeps to the wish', () => {
    solved();
    const plan = (q: Partial<RawCard>) => cardOf(raw({ kind: 'plan', ...q })) as never;
    const ids = (q: Partial<RawCard>) => found(plan(q))!.map((r) => r.i);
    expect(ids({ goal: 'light', least: 2, keep: [] })).toEqual([4, 2, 3]);
    expect(ids({ goal: 'light', least: 2, keep: ['hole'] })).toEqual([2, 3]);
    expect(ids({ goal: 'light', least: 1, keep: ['hole'] })).toEqual([5, 2, 3]);
    expect(ids({ goal: 'strong', keep: ['hole'] })).toEqual([1]);
    expect(ids({ goal: 'light', least: 2.5, keep: ['hole'] })).toEqual([]);
    expect(again(plan({ keep: ['hole'] }))).toBe(true);
    expect(again(plan({ keep: [] }))).toBe(false);
    expect(plan({ least: 40 })).toMatchObject({ least: 5, offered: ['hole'] });
  });
  it('is tried again when something that was kept may change now', () => {
    solved(['hole']);
    expect(found(cardOf(raw({ kind: 'plan', keep: ['hole'] })) as never)).not.toBeNull();
    expect(found(cardOf(raw({ kind: 'plan' })) as never)).toBeNull();
  });
});

describe('the talk', () => {
  const reply = (body: unknown, status = 200) => Promise.resolve(new Response(JSON.stringify(body), { status }));
  beforeEach(() => { helper.clear(); vi.unstubAllGlobals(); });
  it('sends what was said before and closes no question that failed', async () => {
    const sent: any[] = [];
    const answers = [() => reply({ text: 'Tamam', card: raw({}), asks: ['Ya sonra?'] }), () => reply({ error: { message: 'x', field: 'ai_quota' } }, 502), () => reply({ text: 'Oldu', card: raw({}), asks: [] })];
    vi.stubGlobal('fetch', (_: string, init: RequestInit) => { sent.push(JSON.parse(String(init.body))); return answers.shift()!(); });
    await helper.ask('Bir');
    expect(helper.turns.map((q) => q.text)).toEqual(['Bir', 'Tamam']);
    await helper.ask('İki');
    expect(helper.turns.at(-1)).toMatchObject({ error: 'x', ready: true });
    await helper.retry();
    expect(sent.map((q) => q.question)).toEqual(['Bir', 'İki', 'İki']);
    expect(sent[2].talk).toEqual([{ who: 'me', text: 'Bir' }, { who: 'ai', text: 'Tamam' }]);
    expect(helper.turns).toHaveLength(4);
    expect(helper.busy).toBe(false);
  });
  it('goes to no other account', async () => {
    vi.stubGlobal('fetch', (url: string) => reply(url.endsWith('ask') ? { text: 'Tamam', card: raw({}), asks: [] } : { on: true, who: 'chatgpt', chatgpt: { signed: true, waiting: false } }));
    await helper.ask('Bir');
    expect(helper.turns).toHaveLength(2);
    void helper.choose('claude');
    expect(helper.turns).toEqual([]);
  });
  it('an answer that is not wanted any more does not come', async () => {
    let come!: (r: Response) => void;
    vi.stubGlobal('fetch', () => new Promise<Response>((f) => { come = f; }));
    const asked = helper.ask('Bir');
    helper.clear();
    come(await reply({ text: 'geç', card: raw({}), asks: [] }));
    await asked;
    expect(helper.turns).toEqual([]);
    expect(helper.busy).toBe(false);
  });
});
