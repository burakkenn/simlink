/** What the screens of "Kendi parçan" say. */
import { dec, short } from '../lib/format';
import { t, tr } from '../lib/i18n.svelte';
import { ACTIVE, type PartJob } from './job';
import type { Face, FaceKind, PartRow } from './api';

const FACE: Record<FaceKind, string> = {
  plane: 'Düz yüzey {a} × {b} mm', hole: 'Delik Ø{a} mm', cylinder: 'Silindir Ø{a} mm',
  inner: 'İç yuvarlatma R{a} mm', outer: 'Dış yuvarlatma R{a} mm', curved: 'Eğri yüzey',
};
const mm = (v: number) => dec(Number(v.toPrecision(3)));
export const faceName = (f: Face): string => t(FACE[f.kind], { a: mm(f.dims[0] ?? 0), b: mm(f.dims[1] ?? 0) });
export const sizeText = (size: number[]): string => `${size.map(mm).join(' × ')} mm`;
export function massText(grams: number): string {
  return grams >= 1000 ? `${short(grams / 1000)} kg` : `${short(grams)} g`;
}

export const G = 9.80665;
/** What a pressure comes to on its face; a flat one is pushed one way, a curved one from every side. */
export function totalText(face: Face, pressure: number): string {
  const force = pressure * face.area;
  return face.normal ? t('= {n} N, yaklaşık {kg} kg', { n: short(force), kg: short(force / G) }) : t('Yüzeye yayılan toplam: {n} N', { n: short(force) });
}
/** its mass and weight; '' without a density */
export const weightText = (grams: number | null): string => (grams ? `${massText(grams)}, ${short((grams / 1000) * G)} N` : '');

export interface Said { main: string; bad: boolean; amber: boolean; warn: string[] }

/** The sentence of simlink/part/verdict.py and what else must be known. */
export function sayPart(row: PartRow): Said | null {
  const say = row.say, o = row.outputs;
  if (!say) return null;
  const s = short(o.s_watch), edge = o.s_edge == null ? '' : short(o.s_edge), y = say.yield == null ? '' : dec(say.yield);
  const p = say.yield ? short((100 * o.s_watch) / say.yield) : '';
  const main = {
    no_yield: () => t('Akma gerilmesi girilmedi, dayanıp dayanmadığını söyleyemem.'),
    over: () => t('Akma aşıldı: {s} MPa, sınır {y} MPa. Bu hesap akmaya kadar geçerli, sonuca güvenme.', { s, y }),
    sharp: () => t('Bu nokta keskin bir köşe olabilir; gerilme ağla artıyor, gerçek değer olarak alma.'),
    rough: () => t('Ağ yetersiz: gerilme yaklaşık, kesin karar verme.'),
    edge: () => t('Kenardan uzakta dayanıyor, ama sabit kenarda hesaplanan gerilme ({e} MPa) akmanın üstünde. Orası için kesin karar verilemez.', { e: edge }),
    holds: () => (say.edge_higher ? t('Dayanıyor: kenardan uzakta en yüksek gerilme, akmanın %{p} kadarı.', { p })
      : t('Dayanıyor: en yüksek gerilme, akmanın %{p} kadarı.', { p })),
  }[say.code]();
  const warn: string[] = [];
  if (say.edge_higher && say.code !== 'edge') {
    warn.push(t('En yüksek değer ({e} MPa) sabitlediğin yüzeyin kenarında. Orada ağ sıklaştıkça gerilme artabilir, gerçek değer olarak alma.', { e: edge }));
  }
  if (!say.settled && (say.code === 'no_yield' || say.code === 'over')) warn.push(t('Ağ yetersiz: gerilme yaklaşık.'));
  if (say.all_near) warn.push(t('Parçanın tamamı sabit yüzeye çok yakın; gerilme sabit kenarın etkisini de içeriyor.'));
  if (say.large) warn.push(t('Şekil değişimi parçanın kalınlığına göre büyük; bu doğrusal hesap şaşabilir.'));
  return { main, bad: say.code === 'over', amber: say.code === 'edge' || say.code === 'sharp' || say.code === 'rough', warn };
}

/** The state of the solve in the bar and beside Durdur */
export function partJobText(j: PartJob | null): string {
  if (!j || !ACTIVE.includes(j.state)) {
    if (!j || !j.rows.length || j.state === 'boşta') return j?.state === 'hata' ? t('Hata') : t('Boşta · çözümde İTÜ VPN gerekir');
    return j.state === 'durduruldu' ? t('Durduruldu') : j.state === 'hata' || j.rows[0].status !== 'tamam' ? t('Hata') : t('Bitti');
  }
  if (j.stopping) return t('Durduruluyor…');
  if (j.state === 'ANSYS açılıyor') return t('Ağ örülüyor, ANSYS açılıyor…');
  return j.mode === 'refine' ? t('Ağ sıklaştırılıyor…') : t('Çözülüyor…');
}

/** Why the last solve has no result; null: it has, or nothing was solved. */
export function partFailed(j: PartJob | null): string | null {
  if (!j || ACTIVE.includes(j.state)) return null;
  const row = j.rows[0];
  if (j.state === 'durduruldu') return null;
  return j.error ? tr(j.error) : row && row.status !== 'tamam' ? tr(row.message) : null;
}
