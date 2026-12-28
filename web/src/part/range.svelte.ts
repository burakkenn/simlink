/** One size solved at several values. */
import { t } from '../lib/i18n.svelte';
import * as api from './api';
import type { PartView, Sizes, SweepOf } from './api';
import { itemOf, sizeText, type Item, type Sizing } from './sizes.svelte';

export interface Box { keys: string[]; a: number | null; b: number | null; n: number | null }
export const MOST = 20;

/** The sizes in between, evenly; [] while the boxes say nothing that can be solved */
export function stepsOf(box: Box | null): number[] {
  if (!box || problemOf(box)) return [];
  const { a, b, n } = box as { a: number; b: number; n: number };
  return Array.from({ length: n }, (_, i) => Number((a + ((b - a) * i) / (n - 1)).toFixed(4)));
}
export function problemOf({ a, b, n }: Box): string | null {
  if (a === null || b === null || n === null) return 'Başlangıcı, bitişi ve ölçü sayısını yaz.';
  if (!Number.isInteger(n) || n < 2 || n > MOST) return 'Ölçü sayısı 2 ile 20 arasında bir tam sayı olmalı.';
  if (!(b - a >= 0.001 * (n - 1))) return 'Bitiş, başlangıçtan büyük olmalı.';
  return null;
}
/** What the boxes say at first: around the size it has, as far as it goes */
export function firstBox(item: Item, keys: string[], now: number, reach: { low: number; high: number } | null): Box {
  const nice = (v: number) => Number(v.toPrecision(2));
  let [a, b] = item.what === 'move' ? [now - 5, now + 5] : now > 0 ? [nice(now / 2), nice(now * 1.5)] : reach && reach.high < 5 ? [nice(reach.high / 5), nice(reach.high)] : [1, 5];
  if (reach) { a = Math.max(a, reach.low); b = Math.min(b, reach.high); }
  return { keys, a: Number(a.toFixed(4)), b: Number(b.toFixed(4)), n: 5 };
}

export class Range {
  box = $state.raw<Box | null>(null);
  #said = $state.raw<{ of: string; fits: boolean[]; error: string | null } | null>(null);
  #timer: ReturnType<typeof setTimeout> | undefined;
  constructor(private file: () => PartView | null, private sizing: Sizing) {}

  steps = $derived(stepsOf(this.box));
  item = $derived.by(() => { const file = this.file(); return file && this.box ? itemOf(file, this.box.keys[0]) : null; });
  /** what the server is asked about */
  asks = $derived.by(() => (this.box && this.steps.length ? JSON.stringify([this.file()?.id, this.box.keys, this.steps, this.sizing.put]) : ''));
  checking = $derived(!!this.asks && this.#said?.of !== this.asks);
  /** why it cannot be solved, in the language of the page */
  bad = $derived.by((): string | null => {
    if (!this.box) return null;
    const typed = problemOf(this.box);
    if (typed) return t(typed);
    if (this.checking || !this.#said) return null;
    if (this.#said.error) return t(this.#said.error);
    const at = this.#said.fits.indexOf(false);
    return at < 0 ? null : t('{v} bu parçaya sığmıyor; aralığı daralt.', { v: this.text(this.steps[at]) });
  });
  text(v: number): string { return this.item ? sizeText(this.item.what, v) : ''; }
  name = $derived(!this.item ? '' : this.box!.keys.length > 1 ? t('{ad} ({n} tane)', { ad: this.item.name, n: this.box!.keys.length }) : this.item.name);
  span = $derived(this.steps.length ? `${this.text(this.steps[0])} – ${this.text(this.steps[this.steps.length - 1])}` : '');
  /** as the server takes it */
  get sweep(): SweepOf | null { return this.box && this.steps.length ? { keys: [...this.box.keys], values: this.steps } : null; }

  /** whether the faces like this one are in the range with it; undefined: it is not in there */
  all(key: string): boolean | undefined { return this.box?.keys.includes(key) ? this.box.keys.length > 1 : undefined; }
  start(): void {
    const { item, keys, value, reach } = this.sizing;
    if (item) this.box = firstBox(item, keys, value, reach);
  }
  set(change: Partial<Box>): void { if (this.box) this.box = { ...this.box, ...change }; }
  clear(): void { this.box = null; }
  from(s: SweepOf | null | undefined): void { this.box = s ? { keys: [...s.keys], a: s.values[0], b: s.values[s.values.length - 1], n: s.values.length } : null; }
  sizes(v: number): Sizes { return { ...this.sizing.put, ...Object.fromEntries((this.box?.keys ?? []).map((k) => [k, v])) }; }

  /** Asks whether every size fits, a moment after the last change. */
  check(): void {
    clearTimeout(this.#timer);
    const of = this.asks, id = this.file()?.id, { box, steps } = this, put = this.sizing.put;
    if (!of || !id || !box || this.#said?.of === of) return;
    this.#timer = setTimeout(async () => {
      try {
        this.#said = { of, ...(await api.partFits(id, put, box.keys, steps)), error: null };
      } catch (e) {
        this.#said = { of, fits: [], error: e instanceof Error ? e.message : String(e) };
      }
      if (this.asks !== of) this.check();
    }, 250);
  }
}
