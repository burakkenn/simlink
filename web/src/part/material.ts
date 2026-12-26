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
export interface Ready {
  /** also what a run is stored with: never change one */
  name: string;
  /** in its group, where the first word would only repeat the group */
  short?: string;
  /** E GPa, ν, yield MPa, density g/cm³ */
  values: [E: number, nu: number, sy: number, rho: number];
  /** the condition the numbers belong to, and where they come from */
  note: string;
}
const T6 = 'T6: ısıl işlemle sertleştirilmiş hâli. Tipik değerler, kaynak: ASM.', THIN = 'En düşük akma değeri, 16 mm kalınlığa kadar. Kaynak: EN 10025-2.', SOFT = 'Tavlanmış hâli. Tipik değerler, kaynak: ASM.';
/** Where a standard or a producer promises a least yield stress, that one: a part is not called strong on a typical value.
 *  C45, 4140: E, ν and density from Ovako's data sheets. 316L: thyssenkrupp's sheet of 1.4404. 5083: E and ν from Matmatch.
 *  Grade 2: Rolled Alloys. Copper: Kemper, ν from AZoM. Brass: Wieland and Metal Center Group, ν from MakeItFrom (C38500).
 *  718: Special Metals SMC-045. AZ31 yields at 200 MPa when pulled but at 97 when pressed; one number stands for both here. */
export const GROUPS: [name: string, list: Ready[]][] = [
  ['Çelik', [
    { name: 'S235 çeliği', short: 'S235', values: [210, 0.3, 235, 7.85], note: THIN },
    { name: 'S355 çeliği', short: 'S355', values: [210, 0.3, 355, 7.85], note: THIN },
    { name: 'C45 çeliği', short: 'C45', values: [210, 0.3, 305, 7.8], note: 'Normalize edilmiş hâli. En düşük akma değeri, 100 mm kalınlığa kadar. Kaynak: EN 10083-2.' },
    { name: '4140 ıslah çeliği', short: '4140 ıslah', values: [210, 0.3, 650, 7.8], note: 'Su verilip temperlenmiş hâli. En düşük akma değeri, 100 mm çapa kadar. Kaynak: Ovako (42CrMo4).' },
    { name: '304 paslanmaz', values: [193, 0.29, 215, 8], note: SOFT },
    { name: '316L paslanmaz', values: [200, 0.28, 200, 8], note: 'Tavlanmış çubuk. En düşük akma değeri, kaynak: thyssenkrupp (1.4404).' },
  ]],
  ['Alüminyum', [
    { name: 'Al 6061-T6', short: '6061-T6', values: [68.9, 0.33, 276, 2.7], note: T6 },
    { name: 'Al 7075-T6', short: '7075-T6', values: [71.7, 0.33, 503, 2.81], note: T6 },
    { name: 'Al 2024-T3', short: '2024-T3', values: [73.1, 0.33, 345, 2.78], note: 'T3: ısıl işlemden sonra soğuk şekillendirilmiş hâli. Tipik değerler, kaynak: ASM.' },
    { name: 'Al 5083-O', short: '5083-O', values: [71, 0.33, 115, 2.65], note: 'O: tavlanmış, en yumuşak hâli. En düşük akma değeri, 80 mm kalınlığa kadar levha. Kaynak: EN 485-2.' },
  ]],
  ['Titanyum', [
    { name: 'Ti-6Al-4V', values: [113.8, 0.342, 880, 4.43], note: SOFT },
    { name: 'Ti Grade 2', short: 'Grade 2', values: [104.8, 0.32, 275, 4.51], note: 'Tavlanmış saf titanyum. En düşük akma değeri, kaynak: ASTM B265.' },
  ]],
  ['Diğer', [
    { name: 'Bakır', values: [115, 0.34, 180, 8.9], note: 'Cu-ETP, yarı sert (R240). En düşük akma değeri, kaynak: Kemper.' },
    { name: 'Pirinç', values: [97, 0.31, 220, 8.47], note: 'CuZn39Pb3 çubuk (R430). En düşük akma değeri, kaynak: EN 12164.' },
    { name: 'AZ31 magnezyum', values: [44.8, 0.35, 97, 1.77], note: 'Ekstrüzyon. Çekmede 200, basmada 97 MPa’da akar; güvenli olsun diye 97 alındı. Kaynak: AZoM.' },
    { name: 'Inconel 718', values: [200, 0.294, 1034, 8.22], note: 'Yaşlandırılarak sertleştirilmiş hâli. En düşük akma değeri, kaynak: AMS 5662.' },
  ]],
];
export const READY = GROUPS.flatMap(([, list]) => list.map(({ name, values }): [name: string, E: number, nu: number, sy: number, rho: number] => [name, ...values]));
export const noteOf = (name: string | null): string => GROUPS.flatMap(([, list]) => list).find((m) => m.name === name)?.note ?? '';
/** the group a material is in; the first one for a material of one's own */
export const groupOf = (name: string | null | undefined): string => (GROUPS.find(([, list]) => list.some((m) => m.name === name)) ?? GROUPS[0])[0];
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
