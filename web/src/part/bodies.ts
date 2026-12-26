/** An assembly: its parts in rows, how they are joined, what its result says. */
import { dec, short } from '../lib/format';
import { t } from '../lib/i18n.svelte';
import type { Body, PartView, Say } from './api';
import { fails, sayShape, unsure, type Said } from './words';

export const bodyName = (b: Body): string => b.name || t('{n}. parça', { n: b.id });

/** parts of the same shape are one row and have one material */
export interface Group { name: string; ids: number[]; tone: string }
const TONES = ['#d7dee6', '#6f93b8', '#d8b04a', '#79b08c', '#b58bc9', '#c98b6b', '#7cc0c4', '#a3a86a'];
const stem = (name: string) => name.replace(/[ _.:-]*\(?\d+\)?$/, '');
/** as groups() in simlink/part/assembly.py */
export function groupsOf(bodies: Body[]): Group[] {
  return bodies.filter((b) => b.same === b.id).map((b, i) => {
    const mine = bodies.filter((q) => q.same === b.id), stems = new Set(mine.map((q) => stem(q.name)));
    return { name: (mine.length > 1 && stems.size === 1 && [...stems][0]) || bodyName(b), ids: mine.map((q) => q.id), tone: TONES[i % TONES.length] };
  });
}
export const groupText = (g: Group): string => (g.ids.length > 1 ? t('{ad} ({n} adet)', { ad: g.name, n: g.ids.length }) : g.name);

/** joints between the same two rows are one row */
export interface Joint { name: string; pairs: [number, number][] }
export function jointsOf(view: PartView, groups: Group[]): Joint[] {
  const rows = new Map<string, Joint>(), at = (id: number) => groups.findIndex((g) => g.ids.includes(id));
  for (const p of view.pairs ?? []) {
    const [a, b] = [at(p.a), at(p.b)].sort((x, y) => x - y), key = `${a} ${b}`;
    if (!rows.has(key)) rows.set(key, { name: `${groups[a].name} – ${groups[b].name}`, pairs: [] });
    rows.get(key)!.pairs.push([p.a, p.b]);
  }
  return [...rows.values()];
}

/** The parts that no glued joint ties to a fixed face; as floating() in simlink/part/assembly.py */
export function floating(view: PartView, fixed: number[], loose: [number, number][]): Body[] {
  const held = new Set(fixed.map((f) => view.faces.find((q) => q.id === f)?.body ?? 1));
  const ties = (view.pairs ?? []).filter((p) => !loose.some(([a, b]) => a === p.a && b === p.b));
  for (let before = -1; before !== held.size;) {
    before = held.size;
    for (const p of ties) if (held.has(p.a) || held.has(p.b)) held.add(p.a).add(p.b);
  }
  return (view.bodies ?? []).filter((b) => !held.has(b.id));
}

export const factorText = (f: number | null): string => (f === null ? '–' : f > 10 ? t('10 kattan fazla') : t('{n} kat', { n: short(f) }));

/** The row of a group: its part that is nearest to its yield. */
export function rowOf(g: Group, say: Say): { s: number; factor: number | null; settled: boolean } {
  const mine = g.ids.map((id) => say.bodies![id - 1]);
  const lead = mine.reduce((a, b) => (b.s > a.s ? b : a)); // one material: the highest stress is also the nearest to yield
  return { s: lead.s, factor: lead.factor, settled: lead.settled };
}

/** The sentences of an assembly's result; as assembly_lines() in simlink/part/report.py */
export function sayBodies(say: Say, bodies: Body[], glued: boolean): Said {
  const mine = say.bodies![say.body! - 1], ad = bodyName(bodies[say.body! - 1]);
  const s = short(mine.s), y = say.yield == null ? '' : dec(say.yield), p = say.yield ? short((100 * mine.s) / say.yield) : '';
  const main = {
    over: () => t('{ad} parçasında akma aşıldı: {s} MPa, sınır {y} MPa. Bu hesap akmaya kadar geçerli, sonuca güvenme.', { ad, s, y }),
    no_yield: () => t('{ad} için akma gerilmesi girilmedi, montajın dayanıp dayanmadığını söyleyemem.', { ad }),
    sharp: () => t('{ad} parçasında gerilme ağla artıyor. Orası keskin bir köşe olabilir, gerçek değer olarak alma.', { ad }),
    rough: () => t('Ağ yetersiz: {ad} parçasındaki gerilme yaklaşık, kesin karar verme.', { ad }),
    edge: () => t('Kenarlardan uzakta dayanıyor, ama {ad} parçasının tutulduğu ya da birleştiği kenarda gerilme ({e} MPa) akmanın üstünde. Orası için kesin karar verilemez.', { ad, e: short(mine.edge ?? 0) }),
    holds: () => t('Dayanıyor. En çok zorlanan parça {ad}: gerilmesi akmasının %{p} kadarı.', { ad, p }),
    bent: () => t('Dayanmıyor: montaj bu yükte burkulur (yana kaçıp çöker).'),
    close: () => t('Dayanıyor, ama pay az: yük {n} katına çıkarsa montaj burkulur (yana kaçıp çöker).', { n: short(say.buckle ?? 0) }),
  }[say.code]();
  const warn = [...sayShape(say, false), glued ? t('Bütün parçalar yapışık sayıldı. Cıvatalı bir montaj gerçekte daha çok esner ve cıvatalar burada görünenden çok daha fazla zorlanır.')
    : t('Ayrılabilir yüzeyleri birbirine bastıran kuvvet (cıvatanın sıkılması) hesapta yok.')];
  if (say.edge_higher && say.code !== 'edge') {
    warn.push(t('En yüksek değer ({e} MPa) tutulan ya da birleşen bir yüzeyin kenarında, tabloya alınmadı. Orada ağ sıklaştıkça gerilme artabilir, gerçek değer olarak alma.', { e: short(say.edge ?? 0) }));
  }
  if (say.large) warn.push(t('Şekil değişimi parçanın kalınlığına göre büyük; bu doğrusal hesap şaşabilir.'));
  return { main, warn, bad: fails(say.code), amber: unsure(say.code) };
}
