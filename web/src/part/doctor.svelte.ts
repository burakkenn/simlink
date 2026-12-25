/** Parça doktoru on the page: the changes that were solved, the chosen one, and what stands on the stage of it. */
import { decodeScene } from '../stage/result';
import * as api from './api';
import type { Change, DoctorFile, DoctorShape, PartView, Tried } from './api';
import { changeText, HELPS, LIGHTER, placeOf } from './doctorWords';
import type { Mark } from './partStage';
import { decodePart, onStage, type PartScene, type PartShape } from './shape';
import { part } from './store.svelte';

export interface Row extends Tried { i: number }
interface Form extends DoctorShape { shape: PartShape; marks: Mark[] }
interface Seen { scene: PartScene; top: number }
/** scene null: the shape with what comes on and what goes away */
export interface OnStage { shape: PartShape; scene: PartScene | null; top: number; marks: Mark[]; add: string | null; gone: string | null }

class Doctor {
  file = $state.raw<DoctorFile | null>(null);
  goal = $state<'strong' | 'light'>('strong');
  /** the smallest safety factor that will do */
  least = $state(1.5);
  /** the number of the chosen change, from 1 */
  id = $state<number | null>(null);
  look = $state<'shape' | 'before' | 'after'>('shape');
  failed = $state(false);
  /** stays until the next one is there */
  stage = $state.raw<OnStage | null>(null);
  forms = $state.raw<Record<number, Form>>({});
  #scenes = new Map<number, Seen>();
  #key = '';
  #asked = 0;

  readonly now = $derived<Row | null>(this.file ? { ...this.file.before, i: 0 } : null);
  readonly tried = $derived<Row[]>(this.file?.tries.map((q, k) => ({ ...q, i: k + 1 })) ?? []);
  readonly all = $derived<Change[]>(this.tried.flatMap((q) => q.changes));
  readonly pick = $derived(this.tried.find((q) => q.i === this.id) ?? null);
  readonly shown = $derived(this.look === 'before' ? this.now : this.pick ?? this.now);
  /** against yield or buckling, whichever comes first */
  factor(q: Tried): number { return Math.min(this.file!.yield / q.s, q.buckle ?? Infinity); }

  readonly strong = $derived(this.now ? this.tried.filter((q) => this.factor(q) * HELPS > this.factor(this.now!)).sort((a, b) => this.factor(b) - this.factor(a)) : []);
  readonly idle = $derived(this.now ? this.tried.filter((q) => this.factor(q) * HELPS <= this.factor(this.now!)).sort((a, b) => this.factor(b) - this.factor(a)) : []);
  readonly lighter = $derived(this.now ? this.tried.filter((q) => q.volume < LIGHTER * this.now!.volume).sort((a, b) => a.volume - b.volume) : []);
  readonly fit = $derived(this.lighter.filter((q) => this.factor(q) >= this.least - 1e-9));
  readonly unfit = $derived(this.lighter.filter((q) => this.factor(q) < this.least - 1e-9));

  async open(key: string): Promise<void> {
    if (!key || key === this.#key) return;
    this.#key = key;
    this.#asked++;
    this.file = this.stage = null;
    this.forms = {};
    this.#scenes.clear();
    this.failed = false;
    this.goal = 'strong';
    this.least = 1.5;
    try {
      const file = await api.doctorList(...this.#of);
      if (key !== this.#key) return;
      this.file = file;
      this.first();
    } catch {
      if (key !== this.#key) return;
      this.failed = true;
      this.#key = ''; // asked for again when the page is opened again
    }
  }
  get #of(): [string, number] { const at = this.#key.lastIndexOf('|'); return [this.#key.slice(0, at), Number(this.#key.slice(at + 1))]; }

  first(): void { this.choose((this.goal === 'strong' ? this.strong : this.fit)[0]?.i ?? null); }
  aim(goal: 'strong' | 'light'): void { this.goal = goal; this.first(); }
  choose(i: number | null): void { this.id = i; this.look = 'shape'; void this.show(); }
  see(look: 'shape' | 'before' | 'after'): void { this.look = look; void this.show(); }
  /** what is chosen stays chosen while it fits */
  bound(v: number): void { this.least = v; if (!this.pick || !this.fit.includes(this.pick)) this.first(); }

  async #form(i: number, view: PartView): Promise<Form> {
    const had = this.forms[i];
    if (had) return had;
    const key = this.#key, q = this.tried[i - 1], got = await api.doctorShape(...this.#of, i), whole = { ...view, ...got.view };
    const marks = q.changes.flatMap((c, k) => { // a new rounding has no face before: it is shown beside its edge
      const face = whole.faces.find((f) => f.id === c.face), text = changeText(c), twice = q.changes.some((d) => d !== c && changeText(d) === text);
      return face ? [{ face, text: twice ? `${placeOf(c, view, this.all)}: ${text}` : text, ...(got.spots[k]?.length ? { at: got.spots[k] } : {}) }] : [];
    });
    const form = { ...got, shape: decodePart(whole, view), marks };
    if (key === this.#key) this.forms = { ...this.forms, [i]: form };
    return form;
  }
  /** On the same scale and bent as much as the part of now, so that the two can be compared. i 0: the part of now */
  async #scene(i: number, shape: PartShape): Promise<Seen> {
    const had = this.#scenes.get(i);
    if (had) return had;
    const key = this.#key, first = i ? await this.#scene(0, part.shape!) : null;
    const scene = onStage(decodeScene(await (i ? api.doctorScene(...this.#of, i) : api.partScene(this.#of[0], part.row!.mesh_level ?? 0))), shape), top = scene.max.vonmises;
    if (first) { scene.max.vonmises = first.scene.max.vonmises; scene.exaggeration = first.scene.exaggeration; }
    const seen = { scene, top };
    if (key === this.#key) this.#scenes.set(i, seen);
    return seen;
  }
  async show(): Promise<void> {
    const asked = ++this.#asked, { view, shape: old } = part, { id, look } = this;
    if (!view || !old) return;
    this.failed = false;
    try {
      let next: OnStage;
      if (id === null || look === 'before') next = { shape: old, ...await this.#scene(0, old), marks: [], add: null, gone: null };
      else {
        const form = await this.#form(id, view);
        if (asked !== this.#asked) return;
        next = look === 'shape' ? { shape: form.shape, scene: null, top: 0, marks: form.marks, add: form.add, gone: form.gone }
          : { shape: form.shape, ...await this.#scene(id, form.shape), marks: [], add: null, gone: null };
      }
      if (asked === this.#asked) this.stage = next;
    } catch {
      if (asked === this.#asked) this.failed = true;
    }
  }
}
export const doctor = new Doctor();
