/** The proposals of Yardımcı: only what fits the part on screen becomes a card, and nothing happens before its button is pressed. */
import { lang, t } from '../lib/i18n.svelte';
import { doctor, type Row } from '../part/doctor.svelte';
import { HELPS, LIGHTER } from '../part/doctorWords';
import { READY, write } from '../part/material';
import { part, type LoadBox, type Screen as PartScreenName } from '../part/store.svelte';
import { G } from '../part/words';
import type { Kind, RawCard } from './api';
import { opens } from './facts';

/** done: what was made of it; the card is closed then */
/** part: the file it was proposed for */
export type Card = { done?: string; part?: string } & (
  | { kind: 'plan'; goal: 'light' | 'strong'; least: number; keep: Kind[]; offered: Kind[] }
  | { kind: 'load'; view: string; face: number; load: LoadBox; kg: number | null; others: number }
  | { kind: 'material'; name: string }
  | { kind: 'show'; change: number; key: string }
  | { kind: 'open'; screen: PartScreenName });
type Plan = Extract<Card, { kind: 'plan' }>;

export const LEAST = { min: 1, max: 5, step: 0.5 };
export const KEEPS: Record<Kind, string> = { hole: 'Delikler değişmesin', shaft: 'Miller değişmesin', round: 'İç köşe kavisleri değişmesin', edge: 'Keskin iç köşeler kalsın', wall: 'Duvar kalınlıkları değişmesin', extent: 'Dış ölçüler değişmesin' };

/** null: it does not fit what is on the screen */
export const cardOf = (q: RawCard): Card | null => { const card = proposed(q); return card && { ...card, part: part.file?.id }; };
/** It was proposed for another part than the one that is open now. */
export const gone = (card: Card): boolean => card.part !== part.file?.id;
function proposed(q: RawCard): Card | null {
  const own = opens().length > 0 && !!part.view;
  if (q.kind === 'open') { const screen = opens().find((s) => s === q.screen); return screen ? { kind: 'open', screen } : null; }
  if (!own) return null;
  if (q.kind === 'plan') {
    if (!part.doctorFits) return null;
    const goal = q.goal ?? 'light', keep = [...new Set(q.keep)];
    const least = q.least != null && Number.isFinite(q.least) ? Math.min(LEAST.max, Math.max(LEAST.min, q.least)) : goal === 'light' ? 1.5 : 1;
    return { kind: 'plan', goal, least, keep, offered: keep.includes('hole') ? keep : ['hole', ...keep] };
  }
  if (q.kind === 'material') return !part.many && READY.some(([n]) => n === q.material) ? { kind: 'material', name: q.material! } : null;
  if (q.kind === 'show') return part.doctorKey && doctor.tried.some((r) => r.i === q.change) ? { kind: 'show', change: q.change!, key: part.doctorKey } : null;
  if (q.kind !== 'load' || !q.unit || !(q.value! > 0) || !Number.isFinite(q.value)) return null;
  const face = part.face(q.face ?? part.loads[0]?.face ?? -1);
  if (!face || part.fixed.includes(face.id)) return null;
  const unit = q.unit === 'MPa' ? 'MPa' as const : 'N' as const, dir = unit === 'MPa' ? 'n' as const : q.dir ?? 'Z';
  if (dir === 'n' && unit === 'N' && !face.normal) return null;
  const value = q.unit === 'kg' ? q.value! * G : q.value!;
  return { kind: 'load', view: part.view!.id, face: face.id, kg: q.unit === 'kg' ? q.value : null, others: part.loads.filter((x) => x.face !== face.id).length,
    load: { face: face.id, text: write(value, lang() === 'tr', q.unit === 'kg' ? 4 : 6), unit, dir, sign: q.sign ?? (dir === 'Z' ? -1 : 1) } };
}
export const wayText = (q: LoadBox): string => (q.dir === 'n' ? t(q.sign > 0 ? 'Yüzeye dik, içeri doğru' : 'Yüzeye dik, dışarı doğru') : q.dir === 'Z' ? t(q.sign > 0 ? 'Yukarı (Z)' : 'Aşağı (Z)') : t(q.sign > 0 ? '{d} yönünde' : '{d} yönünün tersine', { d: q.dir }));

export function putLoad(card: Extract<Card, { kind: 'load' }>): void {
  if (part.busy || part.view?.id !== card.view || !part.face(card.face) || part.fixed.includes(card.face)) { card.done = t('Bu arada parça değişmiş, yük girilmedi. Yeniden sor.'); return; }
  part.go('setup');
  part.loads = part.loads.some((q) => q.face === card.face) ? part.loads.map((q) => (q.face === card.face ? { ...card.load } : q)) : [...part.loads, { ...card.load }];
  card.done = t('Yük girildi. Yüzeyler ekranında kontrol edip çözebilirsin.');
}
export function putMaterial(card: Extract<Card, { kind: 'material' }>): void {
  if (part.busy || part.many || !part.view || gone(card)) { card.done = t('Bu arada parça değişmiş, malzeme seçilmedi. Yeniden sor.'); return; }
  part.at = 0;
  part.choose(card.name, null);
  part.go('setup');
  card.done = t('Malzeme seçildi. Sonucu görmek için yeniden çöz.');
}

/** Every change that keeps to the wish, the best first; null: the doctor has not looked at this part. */
export function found(card: Plan): Row[] | null {
  const { now, tried, file } = doctor;
  if (!part.doctorKey || !file || !now || missed(card)) return null;
  const fits = tried.filter((q) => !q.changes.some((c) => card.keep.includes(c.what)) && doctor.factor(q) >= card.least - 1e-9 && (card.goal === 'light' ? q.volume < LIGHTER * now.volume : doctor.factor(q) * HELPS > doctor.factor(now)));
  return fits.sort((a, b) => (card.goal === 'light' ? a.volume - b.volume : doctor.factor(b) - doctor.factor(a))).slice(0, 3);
}
/** The doctor was told to leave something as it is that may change now. */
const missed = (card: Plan): boolean => (doctor.file?.keep ?? []).some((k) => !card.keep.includes(k));
/** Combinations with something that must stay were tried; without it there may be others. */
export const again = (card: Plan): boolean => card.keep.some((k) => !doctor.file?.keep?.includes(k)) && doctor.tried.some((q) => q.changes.length > 1 && q.changes.some((c) => card.keep.includes(c.what)));
export function showChange(i: number, card?: Plan): void {
  if (!part.doctorKey) return;
  part.go('doctor');
  if (card) { doctor.goal = card.goal; doctor.least = card.least; }
  doctor.choose(i);
}
