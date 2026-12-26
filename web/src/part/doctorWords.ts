/** What Parça doktoru says about a change: made from the change itself and from what ANSYS found. */
import { short } from '../lib/format';
import { t } from '../lib/i18n.svelte';
import type { Change, DoctorFile, PartView, Tried } from './api';
import { size } from './sizes.svelte';
import { faceName } from './words';

/** changes the stress by more than what a mesh leaves open */
export const HELPS = 0.95, LIGHTER = 0.985;

const upright = (c: Change): boolean => Math.abs(c.axis?.[2] ?? 0) < 0.5;
/** which size of the part an extent is */
function side(c: Change, view: PartView): 'Yükseklik' | 'Uzunluk' | 'Genişlik' {
  const a = (c.axis ?? [0, 0, 1]).map(Math.abs), k = a.indexOf(Math.max(...a));
  return k === 2 ? 'Yükseklik' : view.size[k] >= view.size[1 - k] ? 'Uzunluk' : 'Genişlik';
}
/** 'Dik duvar'; with its face when the part has another such one among the changes */
export function placeOf(c: Change, view: PartView, all: Change[] = []): string {
  if (c.what === 'round') return t('İç köşe');
  if (c.what === 'edge') return t('Keskin iç köşe');
  if (c.what === 'extent') return t(side(c, view));
  if (c.what === 'wall') {
    const name = t(upright(c) ? 'Dik duvar' : 'Yatay duvar'), face = view.faces.find((f) => f.id === c.face);
    return face && all.some((q) => q.what === 'wall' && q.face !== c.face && upright(q) === upright(c)) ? `${name} (${face.dims.map(size).join(' × ')})` : name;
  }
  const many = c.keys.length > 1;
  return c.what === 'hole' ? (many ? t('Delikler ({n} tane)', { n: c.keys.length }) : t('Delik')) : many ? t('Miller ({n} tane)', { n: c.keys.length }) : t('Mil');
}
export const sizeOf = (c: Change, v: number): string => (c.what === 'round' || c.what === 'edge' ? (v ? `R${size(v)}` : t('keskin')) : c.what === 'hole' || c.what === 'shaft' ? `Ø${size(v)}` : `${size(v)} mm`);
export const changeText = (c: Change): string => (c.what === 'wall' || c.what === 'extent' ? `${size(c.old)} → ${size(c.new)} mm` : `${sizeOf(c, c.old)} → ${sizeOf(c, c.new)}`);
export const nameOf = (q: Tried, view: PartView, all: Change[]): string => q.changes.map((c) => placeOf(c, view, all)).join(' + ');

/** what is done to the part */
export function howOf(c: Change): string {
  const by = Math.abs(c.new - c.old), more = c.new > c.old, n = size(by / c.keys.length);
  if (c.what === 'round') return t(more ? 'Köşeye malzeme eklenir, dönüş yumuşar.' : 'Köşedeki kavis küçülür.');
  if (c.what === 'edge') return t('Keskin köşeye malzeme eklenir, kavis olur.');
  if (c.what === 'wall') return t(more ? 'Bir yüzüne {n} mm eklenir, öbür yüzü yerinde kalır.' : 'Bir yüzünden {n} mm alınır, öbür yüzü yerinde kalır.', { n });
  if (c.what === 'extent') return c.keys.length > 1 ? t(more ? 'İki ucuna da {n} mm eklenir.' : 'İki ucundan da {n} mm alınır.', { n }) : t(more ? 'Bir ucuna {n} mm eklenir.' : 'Bir ucundan {n} mm alınır.', { n });
  return c.what === 'hole' ? t(more ? 'Delik {n} mm genişler.' : 'Delik {n} mm daralır.', { n: size(by) }) : t(more ? 'Mil {n} mm kalınlaşır.' : 'Mil {n} mm incelir.', { n: size(by) });
}

/** What came of it, in the numbers of the two solves */
export function whyOf(q: Tried, now: Tried): string {
  const p = (100 * (q.s - now.s)) / now.s, n = short(Math.abs(p)), light = q.volume < LIGHTER * now.volume, g = short((100 * (now.volume - q.volume)) / now.volume);
  const one = q.changes.length === 1 ? q.changes[0].what : null;
  if (q.s < HELPS * now.s) {
    const lead = one === 'round' || one === 'edge' ? t('Köşe yumuşayınca gerilme tek çizgide toplanmıyor.') : one === 'wall' && q.changes[0].new > q.changes[0].old ? t('Kalınlaşan duvar yükü daha rahat taşıyor.')
      : !one ? t('Bu değişiklikler birlikte işe yarıyor.') : '';
    const what = light ? t('En yüksek gerilme %{n} düşüyor, parça da %{g} hafifliyor.', { n, g }) : t('En yüksek gerilme %{n} düşüyor.', { n });
    return lead ? `${lead} ${what}` : what;
  }
  if (q.s <= now.s / HELPS) return light ? t('Buradan malzeme almak en yüksek gerilmeyi neredeyse değiştirmiyor. Parça %{g} hafifliyor.', { g }) : t('En yüksek gerilmeyi neredeyse değiştirmiyor.');
  return light ? t('Burası yük taşıyor: parça %{g} hafifliyor ama en yüksek gerilme %{n} artıyor.', { g, n }) : t('En yüksek gerilme %{n} artıyor.', { n });
}
/** What must be looked at before it is used */
export function careOf(q: Tried): string[] {
  const has = (...what: string[]) => q.changes.some((c) => what.includes(c.what)), out: string[] = [];
  if (!q.settled) out.push(t('Ağ yetersiz: bu satır yaklaşık.'));
  if (q.buckle != null && q.buckle < 3) out.push(t('Yük {n} katına çıkarsa parça burkulur (yana kaçıp çöker).', { n: short(q.buckle) }));
  if (q.edge_higher) out.push(t('Sabit kenardaki yüksek gerilme burada sayılmadı. Uygulayıp yeniden çözünce uyarısını okursun.'));
  if (has('hole', 'shaft')) out.push(t('Çap değişiyor: içine ya da üstüne takılan parça uyuyor mu bak.'));
  else if (has('round', 'edge')) out.push(t('Bu köşeye yaslanan başka bir parça varsa sığdığını kontrol et.'));
  else if (has('extent')) out.push(t('Dış ölçü değişiyor: yerine sığıyor mu bak.'));
  return out;
}

export function weakOf(w: DoctorFile['weak']): { where: string; why: string } {
  if (w.sharp) return { where: t('keskin bir iç köşe'), why: t('Keskin köşede gerilme tek çizgide toplanır.') };
  const why = w.face.kind === 'inner' ? t('Yük burada köşeyi dönüyor, gerilme kavis dar olduğu için toplanıyor.') : w.face.kind === 'hole' ? t('Yük deliğin çevresinden dolaşıyor, gerilme kenarında toplanıyor.')
    : w.wall ? t('Duvar burada {n} mm kalınlığında.', { n: size(w.wall) }) : t('En yüksek gerilme bu yüzeyde.');
  return { where: faceName(w.face), why };
}
