/** What is on the screen of 1000 parça. The stress and what a size does to it come from ANSYS; how far apart the parts are is chosen here. */
import { short } from '../lib/format';
import { lang, t } from '../lib/i18n.svelte';
import { app } from '../lib/store.svelte';
import { material as tests } from '../material/lib/store.svelte';
import { placeOf, sizeOf } from './doctorWords';
import { otherTest, TEST } from './material';
import { below, draw, floor3, limits, loadShare, MORE, moves, PARTS, reach, round, shapes, shares, sizeAt, strength, type Spread } from './spread';
import { part } from './store.svelte';

export { PARTS };
export const whole = (v: number): string => Math.round(v).toLocaleString(lang() === 'en' ? 'en-US' : 'tr-TR');

/** ± % of the strength while no tests say it */
const GUESS = 12;

class Many {
  /** the mean load, in `unit` */
  load = $state(0);
  dy = $state(GUESS); df = $state(20);
  #dt = $state(0.3);
  seed = $state(1);
  picked = $state<number | null>(null);
  /** the field is turned, radians */
  yaw = $state(-0.16);
  #of = '';
  #tests = 'null';

  readonly sy = $derived(part.row?.say?.yield ?? 1);
  /** one load is counted in its own unit; several together in per cent of what was entered */
  readonly unit = $derived(part.setup?.loads.length === 1 ? part.setup.loads[0].unit : '%');
  readonly #entered = $derived(this.unit === '%' ? 100 : part.setup?.loads[0].value ?? 1);
  /** MPa of one unit of load in the part as drawn */
  readonly k = $derived((part.row?.outputs.s_watch ?? 1) / this.#entered);
  /** where the part as drawn starts to yield */
  readonly yields = $derived(this.sy / this.k);
  readonly end = $derived(round(Math.max(1.5 * this.yields, 1.2 * this.#entered)));
  readonly factor = $derived(this.yields / this.load);
  text(v: number): string { return this.unit === '%' ? t('%{v}', { v: short(v) }) : `${v >= 100 ? whole(v) : short(v)} ${this.unit}`; }

  /** sizes ANSYS has looked at; [] before that */
  readonly sizes = $derived(part.sizesKey ? part.job!.many!.sizes : []);
  /** ± mm that the solves reach */
  readonly most = $derived(this.sizes.length ? Math.min(1, floor3(reach(this.sizes) + 1e-9)) : 0);
  get dt(): number { return Math.min(this.#dt, this.most); }
  set dt(v: number) { this.#dt = v; }
  readonly #w = $derived<Spread>({ dy: this.dy, df: this.df, dt: this.dt });
  readonly #here = $derived(draw(PARTS, this.seed, this.sizes.length));
  readonly #far = $derived(draw(MORE, 9999, this.sizes.length));
  readonly #farShapes = $derived(shapes(this.#far, this.sizes, { dy: 0, df: 0, dt: this.dt }));
  /** the load each of the 1000 starts to yield at, as a share of what the part as drawn does */
  readonly limits = $derived(limits(this.#here, shapes(this.#here, this.sizes, this.#w), this.#w));
  readonly #share = $derived(this.load / this.yields);
  bends(i: number): boolean { return this.limits[i] < this.#share; }
  readonly bent = $derived(this.limits.reduce((n, v) => n + (v < this.#share ? 1 : 0), 0));
  readonly #sorted = $derived(limits(this.#far, this.#farShapes, this.#w).sort());
  /** of very many parts, the share that yields */
  readonly share = $derived(below(this.#sorted, this.#share) / MORE);
  /** the load at which one in a thousand yields in the long run */
  readonly safe = $derived(floor3(this.#sorted[MORE / 1000] * this.yields));
  readonly why = $derived(shares(this.#w, this.sizes));
  /** the size that matters most, and what it is called */
  readonly names = $derived(this.sizes.map((q) => `${placeOf(q, part.view!, this.sizes)} ${sizeOf(q, q.old)}`));
  readonly lead = $derived(this.sizes.reduce((a, q, i) => (moves(q, this.dt || this.most) > moves(this.sizes[a], this.dt || this.most) ? i : a), 0));

  about(i: number): { load: number; s: number; y: number; size: string | null } {
    const d = this.#here, w = this.#w, y = this.sy * strength(d, i, w), q = this.sizes[this.lead];
    return { load: this.load * loadShare(d, i, w), y, s: (y * this.#share) / this.limits[i], size: q && this.dt > 0 ? `${placeOf(q, part.view!, this.sizes)} ${sizeOf(q, Number(sizeAt(d, i, this.lead, q, w).toFixed(3)))}` : null };
  }
  /** both curves over the same MPa */
  readonly curves = $derived.by(() => {
    const n = 80, to = Math.max(1.6 * this.sy, 1.5 * this.k * this.load), a = new Float32Array(n), b = new Float32Array(n), d = this.#far;
    for (let i = 0; i < 40_000; i++) {
      const x = Math.floor((n * this.k * this.load * loadShare(d, i, this.#w) * this.#farShapes[i]) / to), y = Math.floor((n * this.sy * strength(d, i, this.#w)) / to);
      if (x < n) a[x]++;
      if (y < n) b[y]++;
    }
    const soft = (v: Float32Array) => v.map((_, i) => [1, 2, 3, 2, 1].reduce((s, w, k) => s + w * (v[i + k - 2] ?? 0), 0) / 9);
    return { to, s: soft(a), y: soft(b) };
  });

  /** how far apart several tensile tests of this material are, ± % */
  readonly tested = $derived.by(() => {
    const r = tests.result, sd = r?.stats?.sd.rp02, mean = r?.results.rp02, n = r?.stats?.n_specimens ?? 0;
    return part.mat.from === TEST && !part.mat.own && !otherTest(part.mat, app.material) && n > 1 && sd != null && mean ? { n, dy: Number(((200 * sd) / mean).toFixed(1)) } : null;
  });

  /** end of the slider of the strength */
  readonly dyEnd = $derived(Math.max(30, Math.ceil(this.tested?.dy ?? 0)));

  /** Another result starts from its own load. */
  open(): void {
    const of = `${part.manyKey}|${this.#entered}|${this.unit}`, by = JSON.stringify(this.tested);
    if (of !== this.#of) { this.#of = of; this.load = this.#entered; this.picked = null; }
    if (by !== this.#tests) { this.#tests = by; this.dy = this.tested?.dy ?? GUESS; }
  }
  again(): void { this.seed++; this.picked = null; }
  /** the next one that bent, for those who cannot tap on it */
  show(): void {
    const from = this.picked ?? -1;
    for (let k = 1; k <= PARTS; k++) { const i = (from + k) % PARTS; if (this.bends(i)) { this.picked = i; return; } }
  }
}
export const many = new Many();
