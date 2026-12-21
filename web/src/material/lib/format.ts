import { lang } from '../../lib/i18n.svelte';

export function num(v: number | null, digits: number): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return '—';
  const s = v.toFixed(digits);
  return lang() === 'en' ? s : s.replace('.', ',');
}
/** As num, but a positive value never shows as zero: it gets one significant digit instead. */
export function small(v: number | null, digits: number): string {
  const zero = v !== null && v > 0 && Number(v.toFixed(digits)) === 0;
  return num(v, zero ? Math.min(6, Math.ceil(-Math.log10(v))) : digits);
}
/** Every digit of a typed-in value (0.499 must not become 0.50). */
export const exact = (v: number): string => (lang() === 'en' ? String(v) : String(v).replace('.', ','));
export const gpa = (eMpa: number | null): string => num(eMpa === null ? null : eMpa / 1000, 1);
export const pct = (fraction: number | null): string => num(fraction === null ? null : fraction * 100, 1);
export const mpa = (v: number | null): string => num(v, 0);
