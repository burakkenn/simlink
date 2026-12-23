/** A row of Geçmiş in words. The server's list keeps its short form ("17 Ara 15:46", "F_max 34.9 kN"). */
import type { RunInfo, TemplateKey } from './api';
import { short } from './format';
import { t, tr } from './i18n.svelte';

const NAMES: Record<TemplateKey | 'part', string> = { part: 'Kendi parçan', plate: 'Delikli plaka', tensile: 'Çekme, yuvarlak', flat: 'Çekme, yassı', notched: 'Çentikli çekme' };
const MONTHS = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık'];

export const runName = (r: RunInfo): string => t(NAMES[r.template] ?? r.template);

/** "17 Aralık 15:46", from the folder's name */
export function runDate(r: RunInfo): string {
  const m = /^\d{4}(\d\d)(\d\d)-(\d\d)(\d\d)/.exec(r.name), month = m && MONTHS[Number(m[1]) - 1];
  return m && month ? `${Number(m[2])} ${t(month)} ${m[3]}:${m[4]}` : tr(r.label);
}

/** "34,9 kN" or "Kt 2,13–2,73"; '' when no case was solved */
export const runResult = (r: RunInfo): string =>
  r.summary.replace(/^F_max /, '').replace(/\d+(\.\d+)?(e[+-]?\d+)?/g, (v) => short(Number(v)));

/** The cases when there are several or one failed, then what else the folder says. */
export function runExtra(r: RunInfo): string {
  const cases = r.n_ok < r.n ? t('{n} durum · {k} tamam', { n: r.n, k: r.n_ok }) : r.n > 1 ? t('{#n} durum', { n: r.n }) : '';
  return [cases, ...(r.template === 'part' ? [r.note] : r.note.split(' · ').map(tr))].filter(Boolean).join(' · ');
}
