/** The material of a part: four boxes, filled from a short list, from the Malzeme step or by hand. */
import { t } from '../lib/i18n.svelte';
import { parseNum } from '../lib/parse';
import type { PartMaterial } from './api';

export type Box = 'E' | 'nu' | 'sy' | 'rho';
export interface MaterialBoxes {
  /** a name of READY, TEST, or null: typed by hand */
  from: string | null;
  /** changed by hand since */
  own: boolean;
  /** as typed; E in GPa, sy in MPa, rho in g/cm³ */
  text: Record<Box, string>;
}
export const TEST = 'Çekme testim';
/** typical values: E GPa, ν, yield MPa, density g/cm³ */
export const READY: [name: string, E: number, nu: number, sy: number, rho: number][] = [
  ['Al 6061-T6', 68.9, 0.33, 276, 2.7], ['S235 çeliği', 210, 0.3, 235, 7.85],
  ['304 paslanmaz', 193, 0.29, 215, 8], ['Ti-6Al-4V', 113.8, 0.342, 880, 4.43],
];
export const BOXES: Box[] = ['E', 'nu', 'sy', 'rho'];
export const NOTHING: MaterialBoxes = { from: null, own: false, text: { E: '', nu: '', sy: '', rho: '' } };

/** `digits`: 6 for reading; 10 for what was typed and has to come back as it was */
export const write = (v: number | null | undefined, comma: boolean, digits = 6): string => {
  const s = v == null ? '' : String(Number(v.toPrecision(digits)));
  return comma ? s.replace('.', ',') : s;
};

export type Wrong = '' | 'empty' | 'number' | 'range';
export function wrong(box: Box, text: string): Wrong {
  const v = parseNum(text);
  if (v === null) return box === 'E' || box === 'nu' ? 'empty' : '';
  if (v === undefined) return 'number';
  const fits = box === 'E' ? v >= 1 && v <= 1000 : box === 'nu' ? v >= 0 && v < 0.5 : v > 0;
  return fits ? '' : 'range';
}

/** null: something in the boxes is missing or wrong */
export function materialOf(m: MaterialBoxes): PartMaterial | null {
  if (BOXES.some((b) => wrong(b, m.text[b]))) return null;
  const v = (b: Box) => parseNum(m.text[b]) ?? null;
  return { E: Number((v('E')! * 1000).toPrecision(9)), nu: v('nu')!, sy: v('sy'), rho: v('rho'), name: m.own && m.from === TEST ? '' : m.from ?? '' };
}

/** What the lists call it. */
export const materialName = (m: MaterialBoxes, test: Parameters<typeof otherTest>[1]): string =>
  (otherTest(m, test) ? t('Önceki çekme testi') : m.from ? t(m.from) + (m.own ? ` ${t('(değiştirildi)')}` : '') : t('Elle girilen'));

/** The boxes of a run that was solved with `m`. */
export function boxesOf(m: PartMaterial, comma: boolean): MaterialBoxes {
  const list = READY.find(([name]) => name === m.name);
  const same = !list || (list[1] * 1000 === m.E && list[2] === m.nu && list[3] === m.sy && list[4] === m.rho);
  return { from: list || m.name === TEST ? m.name : null, own: !same,
    text: { E: write(m.E / 1000, comma, 10), nu: write(m.nu, comma, 10), sy: write(m.sy, comma, 10), rho: write(m.rho, comma, 10) } };
}

/** The values came from a tensile test, but not from the one that is loaded now. */
export function otherTest(m: MaterialBoxes, test: { E: number; nu: number; yield_stress: number } | null): boolean {
  if (m.from !== TEST || m.own) return false;
  const same = (text: string, v: number) => Number(parseNum(text)?.toPrecision(5)) === Number(v.toPrecision(5));
  return !test || !same(m.text.E, test.E / 1000) || !same(m.text.nu, test.nu) || !same(m.text.sy, test.yield_stress);
}
