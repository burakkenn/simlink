import { describe, expect, it } from 'vitest';
import { readdirSync, readFileSync } from 'node:fs';
import type { CaseCount, ErrorField, ParamSpec, Sweep, TemplateInfo, TemplateKey } from './api';
import { faultyParam, invalidSize, MAIN_SIZES, nudge, otherSizes, rowError, rowNotes, rowState, sliderRange, sliderStep, snap, type RowSource } from './mainSizes';
import { showLang } from './i18n.svelte';

const spec = (name: string, def: number, min = 0, max = 1000): ParamSpec => ({ name, label: name, unit: 'mm', default: def, min, max });
/** the parameters as simlink/templates/*.py list them */
const NAMES: Record<TemplateKey, string[]> = {
  plate: ['W', 'L', 't', 'd', 'F', 'E', 'nu'], tensile: ['D', 'L0', 'Lc', 'R', 'Dg', 'defect'],
  notched: ['D', 'd', 'r', 'Le', 'Lc', 'R', 'Dg', 'pull'], flat: ['W', 't', 'L0', 'Lc', 'R', 'Wg', 'defect'],
};
const info = (key: TemplateKey): TemplateInfo => ({ key, title: key, explanation_md: '', main_output: '', params: NAMES[key].map((n) => spec(n, 10)) });
const KEYS = Object.keys(NAMES) as TemplateKey[];

interface Over { sweep?: Sweep; count?: CaseCount | null; error?: ErrorField | null; base?: Record<string, number>;
  frac?: RowSource['frac']; files?: number }
const app = (key: TemplateKey, o: Over = {}): RowSource => ({ template: info(key), templateKey: key, base: o.base ?? {}, sweep: o.sweep ?? {},
  count: o.count ?? null, error: o.error ?? null, frac: o.frac ?? { mode: 'off', eps: null },
  cmp: { files: Array.from({ length: o.files ?? 0 }, () => ({})) } as unknown as RowSource['cmp'] });
const bad = (first_reason: string, n = 1, n_invalid = 1): CaseCount => ({ n, n_invalid, first_reason });

describe('MAIN_SIZES', () => {
  it('is what the design says, in that order', () => {
    expect(MAIN_SIZES).toEqual({ plate: ['d', 'W', 't'], tensile: ['D', 'Lc', 'R'], flat: ['W', 't', 'Lc'], notched: ['d', 'r', 'D'] });
  });
  it.each(KEYS)('%s: every parameter is either a main size or in "Diğer ölçüler"', (key) => {
    const others = otherSizes(info(key)).map((p) => p.name);
    expect(others.filter((n) => MAIN_SIZES[key].includes(n))).toEqual([]);
    expect([...MAIN_SIZES[key], ...others].sort()).toEqual([...NAMES[key]].sort());
  });
});

describe('sliderRange', () => {
  it('is 0.4–2.5 × the default inside the limits of the template', () => {
    expect(sliderRange(spec('d', 10, 0.5, 900), 10)).toEqual([4, 25]);
    expect(sliderRange(spec('D', 12.5, 6, 20), 12.5)).toEqual([6, 20]);
  });
  it('grows to a typed value outside of it, also past the limits of the template', () => {
    expect(sliderRange(spec('d', 10, 0.5, 900), 60)).toEqual([4, 60]);
    expect(sliderRange(spec('D', 12.5, 6, 20), 45)).toEqual([6, 45]);
    expect(sliderRange(spec('D', 12.5, 6, 20), 0)).toEqual([0, 20]);
  });
});

describe('slider steps', () => {
  it('are round numbers that fit the size', () => {
    expect([6.35, 3.18, 12.7, 76.2, 50, 10, 5].map((d) => sliderStep(spec('x', d)))).toEqual([0.05, 0.02, 0.1, 0.5, 0.5, 0.1, 0.05]);
  });
  it('snap lands on a multiple of the step inside the range, without float dust', () => {
    expect(snap(6.374, 0.05, [2.54, 15.875])).toBe(6.35);
    expect(snap(15.875, 0.05, [2.54, 15.875])).toBe(15.85);
    expect(snap(2.54, 0.05, [2.54, 15.875])).toBe(2.55);
    expect(snap(0.3, 0.1, [0, 1])).toBe(0.3);
  });
  it('a key goes to the next round number, also from a typed one between two', () => {
    expect(nudge(6.37, 1, 0.05, [2, 15])).toBe(6.4);
    expect(nudge(6.37, -1, 0.05, [2, 15])).toBe(6.35);
    expect(nudge(6.35, 1, 0.05, [2, 15])).toBe(6.4);
    expect(nudge(6.35, -10, 0.05, [2, 15])).toBe(5.85);
    expect(nudge(15, 1, 0.05, [2, 15])).toBe(15);
  });
  it('at the end of the range a typed value stays', () => {
    expect(nudge(60.03, 1, 0.1, [4, 60.03])).toBe(60.03);
    expect(nudge(0.03, -1, 0.1, [0.03, 5])).toBe(0.03);
  });
});

describe('whose fault it is', () => {
  it.each<[TemplateKey, string, Record<string, number>, string | null]>([
    ['plate', 'Geçersiz: delik çapı d=60 mm, 0 ile plaka genişliği W=50 mm arasında olmalı.', {}, 'd'],
    ['plate', 'Geçersiz: plaka çok kısa (L=200 < 2·W=220); uç etkileri sonucu bozar.', {}, 'L'],
    ['plate', 'Geçersiz: kalınlık, kuvvet ve E sıfırdan büyük olmalı.', { t: 5, F: 0, E: 1 }, 'F'],
    ['plate', 'Geçersiz: Poisson oranı 0 ile 0,5 arasında olmalı (0,5 hariç).', {}, 'nu'],
    ['tensile', 'Geçersiz: ince bölge (Lc=40) ölçü boyundan (L0=50) kısa olamaz.', {}, 'Lc'],
    ['tensile', "Geçersiz: tutucu çapı Dg, ölçü çapı D'den büyük olmalı.", {}, 'Dg'],
    ['tensile', 'Geçersiz: D, L0 ve R sıfırdan büyük olmalı.', { D: 10, L0: 0, R: 5 }, 'L0'],
    ['tensile', 'Geçersiz: kusur 0 ile 0,01 (%1) arasında olmalı.', {}, 'defect'],
    ['flat', "Geçersiz: tutucu genişliği Wg, ölçü genişliği W'den büyük olmalı.", {}, 'Wg'],
    ['flat', 'Geçersiz: geçiş yarıçapı R=1, tutucuya ulaşmak için en az (Wg − W)/2 = 3.75 mm olmalı; yoksa omuzda yay yerine çentik oluşur.', {}, 'R'],
    ['flat', 'Geçersiz: W, t, L0 ve R sıfırdan büyük olmalı.', { W: 10, t: 0, L0: 5, R: 5 }, 't'],
    ['notched', 'Geçersiz: çentik dibi çapı (d=13) dış çaptan (D=12.7) küçük olmalı.', {}, 'd'],
    ['notched', 'Geçersiz: ekstensometre boyu (Le=5) çentiğin genişliğinden (6.4 mm) uzun olmalı; ekstensometre çentiğin iki yanına takılır.', {}, 'Le'],
    ['notched', 'Geçersiz: D, d, r ve ekstensometre boyu sıfırdan büyük olmalı.', { D: 1, d: 1, r: 1, Le: 0 }, 'Le'],
    ['notched', 'Geçersiz: ince bölge (Lc=20) ekstensometre boyundan (Le=25.4) en az 4.24 mm uzun olmalı.', {}, 'Lc'],
    ['notched', 'Geçersiz: geçiş yarıçapı R sıfırdan büyük olmalı.', {}, 'R'],
    ['notched', 'Geçersiz: çekme miktarı sıfırdan büyük olmalı.', {}, 'pull'],
    ['notched', 'bambaşka bir cümle', {}, null],
  ])('%s: %s', (_, reason, base, name) => {
    expect(faultyParam(reason, base)).toBe(name);
  });

  it('knows every sentence the templates can say', () => {
    const dir = new URL('../../../simlink/templates/', import.meta.url);
    const said = readdirSync(dir).filter((f) => f.endsWith('.py'))
      .flatMap((f) => [...readFileSync(new URL(f, dir), 'utf8').matchAll(/"(Geçersiz: [^"]+)/g)].map((m) => m[1]));
    const zero = Object.fromEntries(Object.values(NAMES).flat().map((n) => [n, 0]));
    expect(said.length).toBeGreaterThan(15);
    expect(said.filter((s) => !faultyParam(s, zero))).toEqual([]);
  });
});

describe('rowState', () => {
  it('Diğer ölçüler counts what is inside', () => {
    expect(rowState('more', app('notched'))).toBe('5 ölçü');
    expect(rowState('more', app('plate'))).toBe('4 ölçü');
  });
  it('off', () => {
    const a = app('notched');
    expect([rowState('compare', a), rowState('crack', a), rowState('sweep', a)]).toEqual(['test yok', 'kapalı', 'kapalı']);
  });
  it('on', () => {
    expect(rowState('compare', app('notched', { files: 2 }))).toBe('2 test yüklü');
    expect(rowState('crack', app('notched', { frac: { mode: 'test', eps: null } }))).toBe('testten bulunacak');
    expect(rowState('crack', app('notched', { frac: { mode: 'manual', eps: 0.52 } }))).toBe('ε_f = 0.52');
    expect(rowState('crack', app('notched', { frac: { mode: 'manual', eps: null } }))).toBe('sınır girilmedi');
    expect(rowState('sweep', app('plate', { sweep: { d: [5, 25, 3] } }))).toBe('3 durum');
    expect(rowState('sweep', app('plate', { sweep: { d: [5, 25, 3], W: [40, 60, 4] } }))).toBe('12 durum');
  });
  it('errors', () => {
    const field = (f: string) => ({ message: 'x', field: f });
    expect(rowState('compare', app('notched', { files: 1, error: field('compare') }))).toBe('hatalı');
    expect(rowState('crack', app('notched', { frac: { mode: 'test', eps: null }, error: field('fracture') }))).toBe('hatalı');
    expect(rowState('sweep', app('plate', { sweep: { d: [1, 2, 99] }, error: field('sweep') }))).toBe('hatalı');
    expect(rowState('more', app('plate', { count: bad('Geçersiz: plaka çok kısa (L=20 < 2·W=100); uç etkileri sonucu bozar.') }))).toBe('hatalı');
    expect(rowState('sweep', app('plate', { sweep: { d: [5, 60, 3] },
      count: bad('Geçersiz: delik çapı d=60 mm, 0 ile plaka genişliği W=50 mm arasında olmalı.', 3) }))).toBe('1 geçersiz');
  });
  it('speaks English too', () => {
    showLang('en');
    expect(rowState('more', app('notched'))).toBe('5 dimensions');
    expect(rowState('compare', app('notched', { files: 1 }))).toBe('1 test loaded');
    showLang('tr');
  });
});

describe('where an invalid size is shown', () => {
  const dW = 'Geçersiz: delik çapı d=60 mm, 0 ile plaka genişliği W=50 mm arasında olmalı.';
  it('a main size carries its own error; no row turns red', () => {
    const a = app('plate', { count: bad(dW) });
    expect(invalidSize(a)).toMatchObject({ name: 'd', page: null });
    expect(rowError('more', a)).toBeNull();
    expect(rowNotes(a)).toEqual([]);
  });
  it('a size inside a closed row is named at Çöz with the row', () => {
    const a = app('plate', { count: bad('Geçersiz: Poisson oranı 0 ile 0,5 arasında olmalı (0,5 hariç).') });
    expect(rowNotes(a)).toEqual(['Diğer ölçüler: 1 durum geçersiz, çözülmeyecek: Geçersiz: Poisson oranı 0 ile 0,5 arasında olmalı (0,5 hariç).']);
  });
  it('a value of the sweep belongs to the sweep, another size does not', () => {
    const swept = { sweep: { d: [5, 60, 3] as [number, number, number] } };
    expect(invalidSize(app('plate', { ...swept, count: bad(dW, 3) }))?.page).toBe('sweep');
    expect(invalidSize(app('plate', { ...swept, count: bad('Geçersiz: Poisson oranı 0 ile 0,5 arasında olmalı (0,5 hariç).', 3, 3) }))?.page).toBe('more');
    expect(invalidSize(app('plate', { ...swept, base: { t: 5, F: 1, E: 1 },
      count: bad('Geçersiz: kalınlık, kuvvet ve E sıfırdan büyük olmalı.', 3) }))?.page).toBe('sweep');
  });
  it('a sweep that breaks a rule in every case is to blame, also when the sentence does not name its value', () => {
    const page = (key: TemplateKey, name: string, reason: string, base = {}) => invalidSize(app(key, { sweep: { [name]: [1, 2, 5] }, base, count: bad(reason, 5, 5) }))?.page;
    expect(page('tensile', 'D', "Geçersiz: tutucu çapı Dg, ölçü çapı D'den büyük olmalı.")).toBe('sweep');
    expect(page('flat', 'Wg', 'Geçersiz: geçiş yarıçapı R=5, tutucuya ulaşmak için en az (Wg − W)/2 = 9 mm olmalı; yoksa omuzda yay yerine çentik oluşur.')).toBe('sweep');
    expect(page('plate', 't', 'Geçersiz: kalınlık, kuvvet ve E sıfırdan büyük olmalı.', { t: 5, F: 1, E: 1 })).toBe('sweep');
    expect(page('plate', 't', 'Geçersiz: kalınlık, kuvvet ve E sıfırdan büyük olmalı.', { t: 5, F: 0, E: 1 })).toBe('more'); // F, not the sweep
    expect(page('tensile', 'R', "Geçersiz: tutucu çapı Dg, ölçü çapı D'den büyük olmalı.")).toBe('more');
  });
  it('a sentence nobody recognises is still said at Çöz', () => {
    expect(rowNotes(app('plate', { count: bad('Yeni bir kural.') }))).toEqual(['1 durum geçersiz, çözülmeyecek: Yeni bir kural.']);
  });
  it('every other row error is named too', () => {
    expect(rowNotes(app('notched', { error: { message: 'bos.csv: Dosyada sayısal veri bulunamadı.', field: 'compare' } })))
      .toEqual(['Test karşılaştırması: bos.csv: Dosyada sayısal veri bulunamadı.']);
    expect(rowNotes(app('plate', { error: { message: 'En fazla 2 parametre taranabilir.', field: 'sweep' } })))
      .toEqual(['Birden çok ölçü dene: En fazla 2 parametre taranabilir.']);
  });
});
