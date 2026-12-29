/** The sentence on top of a result: the main number, its distance from the test, and everything that is wrong with it. */
import type { CaseRow, TemplateKey } from './api';
import { dec, pct } from './format';
import { t, tr } from './i18n.svelte';
import { flagText, meshSummary, partial, unmeasured, watched } from './view';

export interface Verdict { main: string; /** never empty when something about the result is wrong */ warn: string[] }

function compared(row: CaseRow, key: TemplateKey): string {
  const o = row.outputs;
  if (key === 'plate') return row.ref_error_pct == null ? '' : t('Heywood hesabından %{v} farklı.', { v: pct(row.ref_error_pct) });
  if (key === 'notched') return o.peak_diff_pct == null ? '' : t('Test ortalamasından %{v} farklı.', { v: pct(o.peak_diff_pct) });
  if (o.max_diff_pct == null) return '';
  return o.uts_diff_pct == null ? t('Akma ile UTS arasında test eğrisinden en çok %{v} farklı; UTS karşılaştırılmadı.', { v: pct(o.max_diff_pct) })
    : t('Akma ile UTS arasında test eğrisinden en çok %{v} farklı, UTS farkı %{u}.', { v: pct(o.max_diff_pct), u: pct(o.uts_diff_pct) });
}

function flagged(row: CaseRow, flag: string, main: string): string {
  const mesh = `${meshSummary([row], main)}.`;
  if (flag === 'ağ yetersiz' && mesh !== '.') return row.flags.includes('ağ yakınsamadı') ? t('Bu sayıya henüz güvenme.') : `${mesh} ${t('Bu sayıya henüz güvenme.')}`;
  if (flag === 'ağ yakınsamadı' && mesh !== '.') return mesh;
  if (flag === 'yerel değer oturmadı') return t('Yerel gerilme ve gerinim ağla hâlâ değişiyor; bu değerlere henüz güvenme.');
  if (flag === 'referanstan sapma' && row.ref_error_pct != null) return t('Referanstan %{v} sapıyor; bu, beklenenden fazla.', { v: pct(row.ref_error_pct) });
  return flagText(flag);
}

export function judge(row: CaseRow, key: TemplateKey): Verdict {
  const o = row.outputs, warn: string[] = [];
  const value = key === 'plate' ? o.kt_net : o.F_max;
  if (row.message) warn.push(tr(row.message));
  if (value == null) return { main: t('Bu durumun sonucu yok.'), warn: warn.length ? warn : [tr(row.status)] };

  const cut = partial(row), cmp = compared(row, key);
  const main = key === 'plate' ? t('Delik kenarındaki en yüksek gerilme, net kesitteki ortalamanın {k} katı.', { k: dec(value) })
    : cut ? t('Çözülen kısımda en yüksek kuvvet {F} kN.', { F: dec(value / 1000) }) : t('Tepe kuvvet {F} kN.', { F: dec(value / 1000) });
  if (cut) warn.push(cmp ? t('Bu eğri yarım kaldı; karşılaştırma yalnızca çözülen kısım içindir.') : t('Bu eğri yarım kaldı.'));
  warn.push(...row.flags.map((f) => flagged(row, f, key === 'plate' ? 'Kt_net' : 'F_max')));

  const n = (row.mesh_level ?? 0) + 1;
  if (row.refine_failed && !row.flags.includes('ağ yakınsamadı')) warn.push(t('{m}. ağ çözülemedi; sonuçlar {n}. ağdan.', { m: n + 1, n }));
  const told = row.flags.some((f) => f === 'ağ yetersiz' || f === 'ağ yakınsamadı' || f === 'yerel değer oturmadı');
  if (!told && unmeasured(row, watched(row)).length) warn.push(t('Bazı değerlerin ağla oturup oturmadığı bilinmiyor.'));
  return { main: cmp ? `${main} ${cmp}` : main, warn };
}

export function verdict(row: CaseRow, key: TemplateKey): string {
  const { main, warn } = judge(row, key);
  return [main, ...warn].join(' ');
}
