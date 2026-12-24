/** What Kırık dedektifi says. */
import { t } from '../lib/i18n.svelte';
import { FITS, NEAR, type Findings } from './crack';
import type { Way } from './live';

const one = (d: Way, i: number): string => (i === 2 ? t(d[2] > 0 ? 'yukarı' : 'aşağı') : `${d[i] > 0 ? '+' : '−'}${'XY'[i]}`);
/** by its largest part, and the next one when that counts too */
export function wayName(d: Way): string {
  const [a, b] = [0, 1, 2].sort((p, q) => Math.abs(d[q]) - Math.abs(d[p]));
  return Math.abs(d[b]) > 0.42 * Math.abs(d[a]) ? t('{a} ile {b} arası', { a: one(d, a), b: one(d, b) }) : one(d, a);
}
/** 100 only when nothing is stressed more */
export const percent = (v: number): string => t('%{v}', { v: v >= 0.995 ? 100 : Math.min(99, Math.round(100 * v)) });

export interface Verdict { main: string; tone: '' | 'amber' | 'bad'; warn: string[] }
export function sayCrack({ suspects: [best], edge }: Findings, settled: boolean): Verdict {
  const warn = settled ? [] : [t('Ağ yetersiz: ipucu kesin değil.')], way = wayName(best.dir);
  if (edge) return { tone: 'amber', main: t('Burası sabitlediğin yüzeyin kenarı; buradan yön kesin çıkmaz.'), warn: [t('Orada gerilme gerçekte olduğundan yüksek hesaplanır, bu yüzden neredeyse her yön uyar.'), ...warn] };
  if (best.match >= FITS) return { tone: '', main: t('Yük büyük olasılıkla şu yöne bindi: {yön}.', { yön: way }), warn };
  if (best.match >= NEAR) return { tone: 'amber', main: t('Tam uyan bir yön yok. En yakını: {yön}. Orada bile asıl zorlanan yer başka.', { yön: way }), warn };
  return { tone: 'bad', main: t('Bu yüzeye binen hiçbir yük burayı en zayıf yer yapmıyor.'), warn };
}
