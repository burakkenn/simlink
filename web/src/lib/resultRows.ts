/** The rows under the result: their names and the short text on the right, about the case on screen. */
import type { CaseRow, TemplateKey } from './api';
import { fmt } from './format';
import { t } from './i18n.svelte';
import type { AppState } from './store.svelte';
import { flagText, isTensile, solved, watched, unmeasured } from './view';

export type ResultPage = 'mesh' | 'crack' | 'table' | 'inverse';
export const RESULT_NAMES: Record<ResultPage, string> = { mesh: 'Ağ', crack: 'Çatlak başlangıcı', table: 'Sonuç tablosu', inverse: 'Ters çözüm' };

export const resultRows = (key: TemplateKey, inverse: boolean): ResultPage[] =>
  ['mesh' as const, ...(key === 'plate' ? [] : ['crack' as const]), 'table' as const, ...(inverse && isTensile(key) ? ['inverse' as const] : [])];

export interface RowText { text: string; bad: boolean }
const good = (text: string): RowText => ({ text, bad: false });
const bad = (text: string): RowText => ({ text, bad: true });

export function meshText(row: CaseRow | null): RowText {
  if (!row?.mesh?.length || row.mesh_level == null) return good(t('yok'));
  const n = row.mesh_level + 1;
  if (row.flags.includes('ağ yetersiz')) return bad(t('{n}. adımda oturmadı', { n }));
  if (row.flags.includes('ağ yakınsamadı')) return bad(flagText('ağ yakınsamadı'));
  if (row.flags.includes('yerel değer oturmadı')) return bad(t('yerel değerler oturmadı'));
  return row.mesh_change_pct == null || unmeasured(row, watched(row)).length ? bad(t('fark ölçülemedi')) : good(t('{n}. adımda oturdu ✓', { n }));
}

export function crackText(row: CaseRow | null, mode: 'test' | 'manual' | undefined): RowText {
  if (!mode || !row || !solved([row]).length) return good(t('hesaplanmadı'));
  const o = row.outputs;
  if (o.crack_dl == null && o.eps_max === 0) return bad(t('değerlendirilemedi')); // the strain could not be read (as FractureCard)
  if (mode === 'test') return o.eps_f == null ? bad(t('bulunamadı')) : good(`ε_f = ${fmt(o.eps_f)}`);
  return o.crack_dl == null ? good(t('sınıra ulaşılamadı')) : good(t('{u} mm uzamada', { u: fmt(o.crack_dl) }));
}

type Source = Pick<AppState, 'rows' | 'job' | 'look' | 'calib' | 'calibBusy' | 'calibApplied' | 'error'>;

export function inverseText(app: Pick<AppState, 'calib' | 'calibBusy' | 'calibApplied' | 'error'>): RowText {
  const c = app.calib;
  if (app.error?.field === 'calibrate' || c?.state === 'hata') return bad(t('hatalı'));
  if (app.calibBusy) return good(t('sürüyor · {i}/{n}', { i: c!.i, n: c!.max }));
  if (!c?.best) return good(t('yapılmadı'));
  if (c.best.worse) return good(t('daha iyisi bulunamadı')); // as InverseCard: these two cannot be used
  if (c.stale) return bad(t('malzeme değişti'));
  return good(app.calibApplied ? t('kullanılıyor') : t('hazır'));
}

export function rowText(page: ResultPage, app: Source): RowText {
  if (page === 'mesh') return meshText(app.look.row);
  if (page === 'crack') return crackText(app.look.row, app.job?.fracture?.mode);
  if (page === 'table') return good(t('{#n} durum', { n: app.rows.length }));
  return inverseText(app);
}
