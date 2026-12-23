import { lang } from './i18n.svelte';

/** Plain numbers (39740, not 3.974e+04); small ones with 4 significant digits. Same rule as v1. */
export function fmt(v: unknown): string {
  if (v === null || v === undefined) return '';
  if (typeof v !== 'number') return String(v);
  if (!Number.isFinite(v)) return '';
  if (Number.isInteger(v) || (Math.abs(v) >= 1000 && Math.abs(v) < 1e9)) return v.toFixed(0);
  return String(Number(v.toPrecision(4)));
}

/** The decimal mark of the language of the screen; the digits stay. */
const local = (s: string) => (lang() === 'en' ? s : s.replace('.', ','));
/** As fmt, inside a sentence: "24,13" */
export const dec = (v: number): string => local(fmt(v));
/** A difference in per cent, inside a sentence: its size alone, two decimals at most. */
export function pct(v: number): string {
  const a = Math.abs(v);
  return a > 0 && a < 0.005 ? `<${local('0.01')}` : local(String(Number(a.toFixed(2))));
}
/** For a scale or a reading that moves: three digits, whole numbers from 100 on. */
export function short(v: number): string {
  if (Math.abs(v) < 5e-7) return '0';
  return local(Math.abs(v) >= 100 ? v.toFixed(0) : String(Number(v.toPrecision(3))));
}
