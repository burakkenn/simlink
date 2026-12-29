/** "Ölçüler": the sizes that stand in front with a slider, and the short text on the right of the rows under them. */
import type { ParamSpec, TemplateInfo, TemplateKey } from './api';
import { fmt } from './format';
import { t, tr } from './i18n.svelte';
import type { AppState, PageKey } from './store.svelte';
import { fileError } from './view';

export const MAIN_SIZES: Record<TemplateKey, string[]> = {
  plate: ['d', 'W', 't'], tensile: ['D', 'Lc', 'R'], flat: ['W', 't', 'Lc'], notched: ['d', 'r', 'D'],
};

/** The rows that open from the sizes; the name is also the heading of the page. */
export type SizesPage = 'more' | 'compare' | 'crack' | 'sweep';
export const PAGE_NAMES: Record<SizesPage, string> = {
  more: 'Diğer ölçüler', compare: 'Test karşılaştırması', crack: 'Çatlak başlangıcı', sweep: 'Birden çok ölçü dene',
};

export const rowsOf = (key: TemplateKey): SizesPage[] =>
  key === 'plate' ? ['more', 'sweep'] : key === 'notched' ? ['more', 'compare', 'crack', 'sweep'] : ['more', 'crack', 'sweep'];

export const mainSizes = (tpl: TemplateInfo): ParamSpec[] =>
  MAIN_SIZES[tpl.key].flatMap((name) => tpl.params.find((p) => p.name === name) ?? []);
export const otherSizes = (tpl: TemplateInfo): ParamSpec[] => tpl.params.filter((p) => !MAIN_SIZES[tpl.key].includes(p.name));

// ---------------------------------------------------------------- slider
export type Range = [number, number];

/** 0.4–2.5 × the default within the template's limits, wide enough for the value that is there now. */
export function sliderRange(spec: ParamSpec, value: number): Range {
  const lo = Math.max(spec.min, 0.4 * spec.default), hi = Math.min(spec.max, 2.5 * spec.default);
  return [Math.min(lo, value), Math.max(hi, value)];
}

/** A round number (1, 2 or 5 × 10ⁿ), about 1/200 of the usual range. */
export function sliderStep(spec: ParamSpec): number {
  const fine = (2.1 * spec.default) / 200;
  const ten = Math.floor(Math.log10(fine) + 1e-9);
  const lead = [5, 2, 1].find((n) => n * 10 ** ten <= fine * (1 + 1e-9)) ?? 1;
  return clean(lead * 10 ** ten, 10 ** ten);
}

/** v without float dust, with the decimals of the step */
const clean = (v: number, step: number) => Number(v.toFixed(Math.max(0, Math.ceil(-Math.log10(step) + 1e-9))));

/** The round value nearest to where the thumb is. */
export function snap(v: number, step: number, [lo, hi]: Range): number {
  const first = Math.ceil(lo / step - 1e-6), last = Math.floor(hi / step + 1e-6);
  return first > last ? v : clean(Math.min(last, Math.max(first, Math.round(v / step))) * step, step);
}

/** n steps on by keyboard. From a value between two steps the first press goes to the next one. */
export function nudge(v: number, n: number, step: number, range: Range): number {
  const from = n > 0 ? Math.floor(v / step + 1e-6) : Math.ceil(v / step - 1e-6);
  const to = snap((from + n) * step, step, range);
  return n > 0 ? Math.max(v, to) : Math.min(v, to);
}

// ---------------------------------------------------------------- errors
/** The server only says why a case is invalid (`validate` in simlink/templates); this finds the size the sentence is about.
 *  Last: other sizes the rule depends on that the sentence gives no value of. */
const SUBJECTS: [RegExp, string | string[], string[]?][] = [
  [/ d=.* W=/, 'd'], [/2·W/, 'L'], [/ kuvvet ve E /, ['t', 'F', 'E']], [/Poisson/, 'nu'],
  [/: D, L0 ve R /, ['D', 'L0', 'R']], [/: W, t, L0 ve R /, ['W', 't', 'L0', 'R']], [/: D, d, r ve /, ['D', 'd', 'r', 'Le']],
  [/\(Lc=/, 'Lc', ['D', 'W']], [/\(Le=/, 'Le', ['D', 'd', 'r']], [/\(d=/, 'd'], [/ Dg, /, 'Dg', ['D']], [/ Wg, /, 'Wg', ['W']], [/ R[= ]/, 'R', ['W', 'Wg']], [/ kusur /, 'defect'], [/ miktar/, 'pull'],
];

export function faultyParam(reason: string, base: Record<string, number>): string | null {
  const names = SUBJECTS.find(([re]) => re.test(reason))?.[1];
  if (!names) return null;
  return typeof names === 'string' ? names : names.find((n) => base[n] <= 0) ?? null;
}

/** the sizes a sentence compares ("d=60 … W=50") or its rule depends on, next to the one it is about */
function compared(reason: string, name: string | null): string[] {
  const [, names, more = []] = SUBJECTS.find(([re]) => re.test(reason)) ?? [];
  return [...[...reason.matchAll(/(\p{L}\w*)=/gu)].map((m) => m[1]), ...more, ...(name === null && Array.isArray(names) ? names : [])];
}

export type RowSource = Pick<AppState, 'template' | 'templateKey' | 'base' | 'sweep' | 'count' | 'error' | 'frac' | 'cmp'>;

/** Why some cases will not be solved: `name` is the size, `page` the closed row it is behind (null: a main size, or unknown). */
export function invalidSize(app: RowSource): { name: string | null; page: SizesPage | null; reason: string } | null {
  const c = app.count;
  if (!c?.n_invalid || !c.first_reason) return null;
  const reason = c.first_reason, name = faultyParam(reason, app.base);
  const swept = Object.keys(app.sweep);
  // some cases are fine, or the sentence names a swept size: the values of the sweep are to blame
  const bySweep = swept.length > 0 && (c.n_invalid < c.n || [name, ...compared(reason, name)].some((n) => n !== null && swept.includes(n)));
  if (bySweep) return { name: null, page: 'sweep', reason };
  return { name, page: name === null || MAIN_SIZES[app.templateKey].includes(name) ? null : 'more', reason };
}

const invalidText = (app: RowSource, reason: string) =>
  t('{n} durum geçersiz, çözülmeyecek: {neden}', { n: app.count!.n_invalid, neden: tr(reason) });
const FIELDS: Partial<Record<SizesPage, string>> = { compare: 'compare', crack: 'fracture', sweep: 'sweep' };

/** What is wrong behind a row, in the language of the screen; null: nothing. */
export function rowError(key: SizesPage, app: RowSource): string | null {
  if (app.error && app.error.field === FIELDS[key]) return fileError(app.error.message);
  const bad = invalidSize(app);
  return bad?.page === key ? invalidText(app, bad.reason) : null;
}

/** The sentences at Çöz: every error behind a closed row, with the name of the row. */
export function rowNotes(app: RowSource): string[] {
  const notes = rowsOf(app.templateKey).flatMap((key) => {
    const e = rowError(key, app);
    return e ? [`${t(PAGE_NAMES[key])}: ${e}`] : [];
  });
  const bad = invalidSize(app);
  if (bad && !bad.page && !bad.name) notes.push(invalidText(app, bad.reason));
  return notes;
}

/** The short text on the right of a row. */
export function rowState(key: PageKey, app: RowSource): string {
  if (key === 'mesh' || key === 'table' || key === 'inverse') return ''; // rows of the result
  if (rowError(key, app)) {
    const c = app.count;
    return key === 'sweep' && c && app.error?.field !== 'sweep' && c.n_invalid < c.n ? t('{#n} geçersiz', { n: c.n_invalid }) : t('hatalı');
  }
  if (key === 'more') return t('{#n} ölçü', { n: app.template ? otherSizes(app.template).length : 0 });
  if (key === 'compare') return app.cmp.files.length ? t('{#n} test yüklü', { n: app.cmp.files.length }) : t('test yok');
  if (key === 'crack') {
    if (app.frac.mode === 'off') return t('kapalı');
    if (app.frac.mode === 'test') return t('testten bulunacak');
    return app.frac.eps === null ? t('sınır girilmedi') : `ε_f = ${fmt(app.frac.eps)}`;
  }
  const sizes = Object.values(app.sweep);
  return sizes.length ? t('{#n} durum', { n: sizes.reduce((n, s) => n * s[2], 1) }) : t('kapalı');
}
