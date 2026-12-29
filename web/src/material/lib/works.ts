/** Recent works kept in the browser, so a page reload (or a later visit) reopens them. */
import type { LoadInfo, Mode } from './api';
import { roundArea } from './area';
import { lang, t } from '../../lib/i18n.svelte';

/** Numune bilgisi (mm), except A₀ and L₀ which the analysis reads too. Missing in works saved before it existed. */
export interface Sizes {
  shape: 'round' | 'flat';
  D: number | null;
  width: number | null;
  thickness: number | null;
  Lc: number | null;
  R: number | null;
  Dg: number | null;
}

export interface SavedSpecimen {
  info: LoadInfo;
  own: {
    mode: Mode; x_col: string; y_col: string; A0: number | null; L0: number | null;
    range: [number, number] | null; x2_col: string | null;
  } & Partial<Sizes>;
  included: boolean;
}

export interface Work {
  id: string;
  title: string;
  savedAt: number;
  specimens: SavedSpecimen[];
  /** E_fixed is missing in works saved before it existed. */
  shared: { nu: number; z_pct: number | null; alpha: number | null; E_fixed?: number | null };
  view: number;
  /** A Workbench table instead of tests: its one "specimen" holds the file and the sizes. E in GPa. */
  table?: { E: number | null };
}

/** The part of Storage this needs; localStorage in the browser, a Map in tests. */
export interface KV {
  getItem(k: string): string | null;
  setItem(k: string, v: string): void;
  removeItem(k: string): void;
}

const LIST = 'materialfit.works';
const CURRENT = 'materialfit.current';
/** Kept in storage; the empty screen shows the first SHOWN of them. */
const MAX_WORKS = 12;
export const SHOWN = 5;

export function listWorks(kv: KV | null): Work[] {
  if (!kv) return [];
  try {
    const w = JSON.parse(kv.getItem(LIST) ?? '[]');
    return Array.isArray(w) ? w.filter((x) => x && typeof x.id === 'string' && Array.isArray(x.specimens) && x.specimens.length) : [];
  } catch {
    return [];
  }
}

function put(kv: KV, key: string, value: string | null) {
  try {
    if (value === null) kv.removeItem(key);
    else kv.setItem(key, value);
  } catch {
    /* storage full or blocked: the work just is not remembered */
  }
}
function current(kv: KV | null): string | null {
  try {
    return kv?.getItem(CURRENT) ?? null;
  } catch {
    return null;
  }
}
const write = (kv: KV, works: Work[]) => put(kv, LIST, JSON.stringify(works.slice(0, MAX_WORKS)));

/** Same files, no name: a repeated load of the same data, which replaces the older entry. */
const sameFiles = (a: Work, b: Work) =>
  !a.table === !b.table && a.specimens.map((s) => s.info.name).join('\n') === b.specimens.map((s) => s.info.name).join('\n');

export function saveWork(kv: KV | null, work: Work): void {
  if (!kv) return;
  const rest = listWorks(kv).filter((w) => w.id !== work.id && !(!w.title && !work.title && sameFiles(w, work)));
  write(kv, [work, ...rest]);
  put(kv, CURRENT, work.id);
}

export function dropWork(kv: KV | null, id: string): void {
  if (!kv) return;
  write(kv, listWorks(kv).filter((w) => w.id !== id));
  if (current(kv) === id) put(kv, CURRENT, null);
}

export function currentWork(kv: KV | null): Work | null {
  const id = current(kv);
  return id ? listWorks(kv).find((w) => w.id === id) ?? null : null;
}

/** "Boş hâle dön": the empty string says the screen was emptied on purpose, so a reload keeps it empty. */
export function clearCurrent(kv: KV | null): void {
  if (kv) put(kv, CURRENT, '');
}

export function startedEmpty(kv: KV | null): boolean {
  return current(kv) === '';
}

/** What the recent list shows: the name, or the file name when the work has none. */
export function workLabel(w: Work): { title: string; sub: string } {
  const names = w.specimens.map((s) => s.info.name);
  const files = names.length > 1 ? `${names[0]} +${names.length - 1}` : names[0];
  const own = w.specimens[0].own;
  if (w.table) {
    const sub = t('Workbench tablosu');
    return w.title ? { title: w.title, sub: [files, sub].join(' · ') } : { title: files, sub };
  }
  const mode = own.mode === 'force_extension' ? t('Kuvvet–Uzama') : t('Gerilme–Gerinim');
  const parts = [mode];
  if (names.length > 1) parts.push(t('{n} numune', { n: names.length }));
  else if (own.mode === 'force_extension' && own.A0 !== null) {
    const a = String(roundArea(own.A0));
    parts.push(`A₀ ${lang() === 'en' ? a : a.replace('.', ',')} mm²`);
  }
  return w.title
    ? { title: w.title, sub: [files, ...parts].join(' · ') }
    : { title: files, sub: parts.join(' · ') };
}

export function ago(then: number, now = Date.now()): string {
  const min = Math.floor((now - then) / 60000);
  if (min < 1) return t('az önce');
  if (min < 60) return t('{n} dk önce', { n: min });
  const h = Math.floor(min / 60);
  if (h < 24) return t('{n} sa önce', { n: h });
  const d = Math.floor(h / 24);
  return d === 1 ? t('dün') : t('{n} gün önce', { n: d });
}

export function newId(): string {
  return typeof crypto !== 'undefined' && 'randomUUID' in crypto
    ? crypto.randomUUID()
    : `${Date.now().toString(36)}${Math.random().toString(36).slice(2)}`;
}
