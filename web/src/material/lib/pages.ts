/** The rows of the Malzeme panel, the short text on each, and the page a refused value belongs to. */
import { t } from '../../lib/i18n.svelte';
import { roundArea } from './area';
import { exact } from './format';
import type { AppState } from './store.svelte';

export type MatPage = 'file' | 'range' | 'samples' | 'workbench' | 'all';
export type MatView = Pick<AppState, 'table' | 'multi' | 'isAverage' | 'error' | 'specimens' | 'inputs' | 'result' | 'mixed'>;

export const MAT_NAMES: Record<MatPage, string> = {
  file: 'Dosya ve numune bilgisi', range: 'E hesap aralığı', samples: 'Numuneler', workbench: 'Workbench tablosu', all: 'Bütün sonuçlar',
};

export const matPages = (app: Pick<MatView, 'table'>): MatPage[] => (app.table ? ['file'] : ['file', 'range', 'samples', 'workbench', 'all']);

const PAGE_OF: Record<string, MatPage> = { range: 'range', E_fixed: 'range', A0: 'file', L0: 'file', columns: 'file', nu: 'file', Z: 'file' };
export const errorPage = (field: string): MatPage | null => PAGE_OF[field] ?? null;

function specimen(app: MatView): string {
  const i = app.inputs, round = i.shape === 'round';
  const main = round ? 'D' : 'width';
  if (app.mixed('shape') || app.mixed(main) || (i[main] === null && app.mixed('A0'))) return t('numuneye göre');
  const shape = round ? t('yuvarlak') : t('yassı');
  if (i[main] !== null) return `${shape}, ${exact(i[main])} mm`;
  if (i.mode === 'force_extension' && i.A0 !== null) return `${shape}, A₀ ${exact(roundArea(i.A0))} mm²`;
  return t('ölçü girilmedi');
}

function range(app: MatView): string {
  const i = app.inputs;
  if (i.E_fixed !== null) return t('sabit, {E} GPa', { E: exact(i.E_fixed) });
  if (app.isAverage) return t('numuneye göre');
  const mpa = ([lo, hi]: [number, number]) => `${Math.round(lo)}–${Math.round(hi)} MPa`;
  if (i.range) return mpa(i.range);
  return app.result ? `${t('otomatik')}, ${mpa(app.result.auto_range)}` : t('otomatik');
}

export function matRow(page: MatPage, app: MatView): { text: string; bad: boolean } {
  if (app.error && errorPage(app.error.field) === page) return { text: t('hatalı'), bad: true };
  const r = app.result?.results;
  const text = page === 'file' ? specimen(app)
    : page === 'range' ? range(app)
    : page === 'samples' ? t('{#n} test', { n: app.multi ? app.specimens.length : 1 })
    : page === 'workbench' ? (app.result?.brittle ? t('yalnızca E ve ν') : t('indir'))
    : t('{#n} değer', { n: r && r.upper_yield !== null && r.lower_yield !== null ? 7 : 6 });
  return { text, bad: false };
}
