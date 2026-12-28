/** Other sizes for a part with one body: what is chosen, what is on it, and the server that makes it (simlink/part/resize.py). */
import { dec } from '../lib/format';
import { t } from '../lib/i18n.svelte';
import * as api from './api';
import type { Edge, Face, PartForm, PartView, Sizes } from './api';
import { faceName } from './words';

export const size = (v: number): string => dec(Number(v.toFixed(3)));
export const keyOf = (id: number, made: Record<string, string> = {}): string => made[id] ?? `f${id}`;
export type What = 'across' | 'round' | 'move';
export interface Item { key: string; what: What; base: number; name: string; face: Face | null }

/** What a key stands for; null: nothing here can change it */
export function itemOf(file: PartView, key: string): Item | null {
  if (key.startsWith('e')) return { key, what: 'round', base: 0, name: t('Yeni yuvarlatma'), face: null };
  const face = file.faces.find((f) => `f${f.id}` === key);
  if (!face || face.kind === 'curved') return null;
  const what = face.kind === 'plane' ? 'move' : face.kind === 'hole' || face.kind === 'cylinder' ? 'across' : 'round';
  return { key, what, base: what === 'move' ? 0 : face.dims[0], name: faceName(face), face };
}

/** The keys of all faces like this one, itself among them */
export function likeOf(file: PartView, key: string): string[] {
  const item = itemOf(file, key), f = item?.face;
  if (!f || item.what === 'move') return [key];
  return file.faces.filter((g) => g.kind === f.kind && Math.abs(g.dims[0] - f.dims[0]) < 1e-3 && Math.abs(g.area - f.area) < 0.01 * f.area).map((g) => `f${g.id}`);
}

/** Without what is as in the file: that is no change. */
export function changed(file: PartView | null, sizes: Sizes): Sizes {
  return Object.fromEntries(Object.entries(sizes).filter(([key, v]) => { const item = file && itemOf(file, key); return !item || Math.abs(v - item.base) >= 1e-9; }));
}

export const sizeText = (what: What, v: number): string =>
  what === 'across' ? `Ø${size(v)}` : what === 'round' ? (v ? `R${size(v)}` : t('keskin')) : `${v > 0 ? '+' : v < 0 ? '−' : ''}${size(Math.abs(v))} mm`;

export interface Change { keys: string[]; name: string; text: string }
/** One line for every change; faces that are alike and changed alike share one. */
export function changesOf(file: PartView, sizes: Sizes): Change[] {
  const out: Change[] = [], done = new Set<string>();
  for (const [key, v] of Object.entries(sizes)) {
    const item = itemOf(file, key);
    if (!item || done.has(key)) continue;
    const like = likeOf(file, key), keys = like.length > 1 && like.every((k) => sizes[k] === v) ? like : [key];
    keys.forEach((k) => done.add(k));
    const text = item.what === 'move' ? t(v > 0 ? '{v} mm dışarı' : '{v} mm içeri', { v: size(Math.abs(v)) }) : `${sizeText(item.what, item.base)} → ${sizeText(item.what, v)}`;
    out.push({ keys, name: keys.length > 1 ? t('{ad} ({n} tane)', { ad: item.name, n: keys.length }) : item.name, text });
  }
  return out;
}

export class Sizing {
  /** what is on the part now */
  put = $state.raw<Sizes>({});
  edges = $state.raw<Edge[]>([]);
  /** faces that new roundings made: number -> key */
  made = $state.raw<Record<string, string>>({});
  key = $state<string | null>(null);
  /** the faces like the chosen one change with it */
  all = $state(true);
  /** what the slider says while the part is on its way */
  draft = $state<number | null>(null);
  reach = $state.raw<{ low: number; high: number } | null>(null);
  error = $state<string | null>(null);
  busy = $state(false);
  /** what was asked for meanwhile, each from what is on the part then: one that did not fit is not in there */
  #next: ((now: Sizes) => Sizes)[] = [];
  #running: Promise<void> | null = null;
  #asked = 0;
  #asking = false;

  /** `file`: the part as in the file; `show`: puts the changed one on screen */
  constructor(private file: () => PartView | null, private show: (view: PartView) => void) {}

  item = $derived.by(() => { const file = this.file(); return file && this.key ? itemOf(file, this.key) : null; });
  like = $derived.by(() => { const file = this.file(); return file && this.key ? likeOf(file, this.key) : []; });
  keys = $derived(this.all ? this.like : this.key ? [this.key] : []);
  value = $derived(this.draft ?? (this.key ? this.put[this.key] : undefined) ?? this.item?.base ?? 0);
  changes = $derived.by(() => { const file = this.file(); return file ? changesOf(file, this.put) : []; });

  clear(): void {
    this.#next = [];
    this.#asked++;
    this.put = {};
    this.edges = [];
    this.made = {};
    this.leave();
  }
  leave(): void { this.key = this.draft = this.reach = this.error = null; }

  /** the first look at the edges; later every change brings them */
  async open(): Promise<void> { if (!this.edges.length && !this.busy) await this.load(this.put); }
  async load(sizes: Sizes): Promise<boolean> {
    this.#next = [() => sizes];
    await this.#flow();
    return !this.error;
  }

  /** `all`: with the faces like it; left out: when they all have its size */
  pick(key: string, all?: boolean): void {
    this.error = null;
    this.draft = null;
    const file = this.file();
    if (!file || !itemOf(file, key)) {
      this.key = this.reach = null;
      this.error = 'Bu yüzeyin ölçüsü buradan değiştirilemiyor.';
      return;
    }
    if (key !== this.key) this.reach = null;
    this.key = key;
    this.all = all ?? this.like.every((k) => this.put[k] === this.put[key]);
    void this.#ask();
  }
  setAll(all: boolean): void {
    this.all = all;
    if (all && this.like.some((k) => this.put[k] !== this.put[this.key!])) this.set(this.value);
    else void this.#ask();
  }
  set(v: number): void {
    const { item } = this;
    if (!item || !Number.isFinite(v)) return;
    this.draft = v;
    this.#change(this.keys, Math.abs(v - item.base) < 1e-9 ? null : v);
    void this.#flow();
  }
  undo(keys: string[]): void {
    this.draft = null;
    this.#change(keys, null);
    void this.#flow();
  }
  undoAll(): void {
    this.leave();
    this.#next = [() => ({})];
    void this.#flow();
  }
  #change(keys: string[], v: number | null): void {
    this.#next.push((now) => {
      const out = { ...now };
      for (const k of keys) if (v === null) delete out[k]; else out[k] = v;
      return out;
    });
  }

  /** one at a time, and only the latest of what the slider asked for meanwhile */
  #flow(): Promise<void> {
    if (this.#running) return this.#running;
    const run = this.#run();
    if (this.busy) this.#running = run;
    return run;
  }
  async #run(): Promise<void> {
    this.busy = true;
    let asked = this.#asked;
    while (this.#next.length) {
      const file = this.file(), want = this.#next.reduce((now, f) => f(now), this.put);
      this.#next = [];
      asked = this.#asked;
      if (!file) break;
      try {
        const form = await api.partSizes(file.id, want);
        if (asked !== this.#asked) continue; // another part was opened meanwhile
        this.#take(form, want);
        this.error = null;
      } catch (e) {
        if (asked !== this.#asked) continue;
        if (!this.#next.length) this.error = e instanceof Error ? e.message : String(e);
      }
    }
    this.busy = false;
    this.#running = null;
    if (asked === this.#asked) { this.draft = null; if (this.key) void this.#ask(); }
  }
  #take(form: PartForm, sizes: Sizes): void {
    const { edges, made, ...view } = form;
    this.put = sizes;
    this.edges = edges;
    this.made = made;
    this.show(view);
  }
  /** How far the slider goes. One question at a time: what was asked about meanwhile and left again does not count. */
  async #ask(): Promise<void> {
    if (this.#asking) return;
    this.#asking = true;
    for (let done = false; !done;) {
      const file = this.file(), { keys, put } = this, asked = this.#asked;
      if (!file || !keys.length) break;
      const reach = await api.partReach(file.id, put, keys).catch(() => null); // without it the box still takes numbers
      done = asked === this.#asked && this.keys.join() === keys.join() && this.put === put;
      if (done) this.reach = reach;
    }
    this.#asking = false;
  }
}
