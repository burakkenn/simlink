/** What was typed, kept over a reload of the page. One entry in sessionStorage, so every tab has its own. With an old
 *  run open (Geçmiş) it belongs to that run and also holds what was typed before (`run`). */
import type { Sweep, TemplateKey } from './api';
import type { Origin } from './view';
import type { KV } from '../material/lib/works';

/** Çatlak başlangıcı */
export interface Frac { mode: 'off' | 'test' | 'manual'; eps: number | null }
/** What an old run replaced, until its view ends. `put`: what the run wrote there; anything else there by then is the
 *  user's own and stays (AppState.#typedBack). */
export interface Typed {
  boxes: Record<string, { base: Record<string, number>; origins: Record<string, Origin>; sweep: Sweep;
    put: { base: Record<string, number>; sweep: Sweep };
    /** a number of the sweep was typed since: it stays, also if it is the run's again */
    swept?: boolean }>;
  /** edited: as `swept` */
  frac?: { kept: Frac; put: Frac; edited?: boolean };
  key: TemplateKey;
  /** false: there is no solution to go back to, only these values */
  solved: boolean;
}
export interface Kept {
  /** the old run that is open. material: AppState.#openedWith */
  run: { folder: string; typed: Typed; material: string | null } | null;
  /** what the material had given the boxes (AppState.#filled) */
  filled: string | null;
  /** the boxes as they are */
  bases: Record<string, Record<string, number>>;
  origins: Record<string, Record<string, Origin>>;
  sweeps: Record<string, Sweep>;
  frac: Frac;
}

/** the number goes up when the shape of `Kept` changes: an older entry is then not read */
const KEY = 'simlink.typed.v2';

/** The tab's own store; null where the browser gives none. */
export function tabStore(): KV | null {
  try { return typeof window === 'undefined' ? null : window.sessionStorage; } catch { return null; }
}

/** null: there is nothing to keep */
export function writeKept(kv: KV | null, kept: Kept | null): void {
  try {
    if (kept) kv?.setItem(KEY, JSON.stringify(kept));
    else kv?.removeItem(KEY);
  } catch { /* full or blocked: a reload just forgets the values */ }
}

/** `names`: the boxes of every template. An entry that does not fit them exactly is not used at all. */
export function readKept(kv: KV | null, names: Record<string, string[]>): Kept | null {
  try {
    const k = JSON.parse(kv?.getItem(KEY) ?? 'null');
    return isKept(k, names) ? k : null;
  } catch { return null; }
}

const isMap = (x: unknown, each: (v: unknown, key: string) => boolean): boolean =>
  !!x && typeof x === 'object' && !Array.isArray(x) && Object.entries(x).every(([k, v]) => each(v, k));
const isFrac = (f: any): boolean => !!f && ['off', 'test', 'manual'].includes(f.mode) && (f.eps === null || Number.isFinite(f.eps));

function isKept(k: any, names: Record<string, string[]>): k is Kept {
  const known = (key: string) => key in names;
  const some = (x: unknown) => isMap(x, Number.isFinite); // an old run may have had fewer boxes
  const base = (x: any, key: string) => known(key) && some(x) && names[key].every((n) => n in x);
  const origins = (x: unknown) => isMap(x, (o) => typeof o === 'string');
  const sweep = (x: unknown) => isMap(x, (r) => Array.isArray(r) && r.length === 3 && r.every(Number.isFinite));
  const text = (x: unknown) => x === null || typeof x === 'string';
  const boxes = !!k && text(k.filled) && isMap(k.bases, base) && isMap(k.origins, (x, key) => known(key) && origins(x))
    && isMap(k.sweeps, (x, key) => known(key) && sweep(x)) && isFrac(k.frac);
  if (!boxes || k.run === null) return boxes;
  const t = k.run?.typed;
  return !!t && typeof k.run.folder === 'string' && text(k.run.material)
    && known(t.key) && typeof t.solved === 'boolean' && (t.frac === undefined || (isFrac(t.frac.kept) && isFrac(t.frac.put)))
    && isMap(t.boxes, (b: any, key) => base(b?.base, key) && origins(b.origins) && sweep(b.sweep) && some(b.put?.base) && sweep(b.put?.sweep));
}
