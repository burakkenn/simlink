/** The small curve of the result: its points in the units of the full chart, its axes and the reading under the scrubber. */
import type { CaseRow, JobStatus, TemplateKey } from './api';
import { short } from './format';
import { t } from './i18n.svelte';
import { isTensile } from './view';
import { momentAt } from '../stage/result';

export type Point = [number, number];
/** Points in the units of the axes: N becomes kN where the chart shows a force. */
export const inUnits = (points: Point[], key: TemplateKey): Point[] => (key === 'notched' ? points.map(([x, y]) => [x, y / 1000]) : points);

export function shownCurve(row: CaseRow, key: TemplateKey): Point[] {
  return key === 'plate' ? [] : inUnits((isTensile(key) ? row.outputs.eng_curve : row.outputs.curve) ?? [], key);
}

export const readout = ([x, y]: Point, key: TemplateKey): string =>
  isTensile(key) ? t('gerinim {x}, {y} MPa', { x: short(x), y: short(y) }) : `${short(x)} mm, ${short(y)} kN`;

export interface ReadPart { name: string; value: string; unit: string }
/** The same reading in parts, for the big numbers; the plate: its load in % instead of a point. */
export function readParts(at: Point | number, key: TemplateKey): ReadPart[] {
  if (typeof at === 'number') return [{ name: t('Yük'), value: t('%{v}', { v: at }), unit: '' }];
  const [x, y] = at.map(short);
  return isTensile(key) ? [{ name: t('Gerinim'), value: x, unit: '' }, { name: t('Gerilme'), value: y, unit: 'MPa' }]
    : [{ name: t('Uzama'), value: x, unit: 'mm' }, { name: t('Kuvvet'), value: y, unit: 'kN' }];
}

/** The height of the chart in a window this high: small enough for the rows below at 765 px, higher where there is room. */
export const chartHeight = (window: number): number => Math.round(Math.min(280, Math.max(174, 174 + (window - 765) * 0.4)));

/** The real tests of a run. An averaged material has every specimen in specimen_curves; test_curve is then their mean. */
export function testLines(job: JobStatus | null, key: TemplateKey): { tests: Point[][]; mean: Point[] | null } {
  if (!job || key === 'plate') return { tests: [], mean: null };
  if (key === 'notched') return { tests: (job.test_curves ?? []).map((c) => inUnits(c.points, key)), mean: null };
  const each = (job.specimen_curves ?? []).map((c) => c.points), one = job.test_curve ?? null;
  return each.length ? { tests: each, mean: one } : { tests: one ? [one] : [], mean: null };
}

type Saved = { frames: { i: number }[] };

/** The place of a scrubber at `pos` (null: the end) as an index on outputs.curve. */
function placeOn(row: CaseRow, key: TemplateKey, pos: number | null): number {
  const shown = shownCurve(row, key).length, solved = row.outputs.curve?.length ?? shown;
  if (pos === null) return solved ? solved - 1 : Infinity;
  return shown === solved || shown < 2 ? pos : (pos * (solved - 1)) / (shown - 1);
}
const moment = (row: CaseRow, key: TemplateKey, pos: number | null, scene: Saved) =>
  momentAt(scene.frames, row.outputs.curve ?? row.outputs.eng_curve ?? [], placeOn(row, key, pos));

/** What the 3D shows for a scrubber at `pos` (null: the end), for Stage.setLoad; the plate: its load, 0–1. */
export function stageLoad(row: CaseRow, key: TemplateKey, pos: number | null, scene: Saved | null): number {
  if (key === 'plate') return pos === null ? 1 : pos / 100;
  return scene ? moment(row, key, pos, scene).x : placeOn(row, key, pos);
}

/** What to say when the 3D does not show the point under the scrubber itself; null: it does. */
export function sceneGap(row: CaseRow, key: TemplateKey, pos: number | null, scene: Saved): string | null {
  const points = shownCurve(row, key), solved = row.outputs.curve?.length ?? points.length;
  if (key === 'plate' || !points.length) return null;
  const last = scene.frames[scene.frames.length - 1].i;
  if (last > solved - 1) return t('3D kaydı bu eğriyle uyuşmuyor; renkler bu noktaya ait olmayabilir.');
  const an = (i: number) => readout(points[Math.round((i * (points.length - 1)) / (solved - 1 || 1))], key);
  if (placeOn(row, key, pos) > last) return t('Eğrinin bu kısmının 3D kaydı yok; son kayıtlı an gösteriliyor ({an}).', { an: an(last) });
  // cut at the crack limit, the curve ends between two solved steps; the 3D has the second one
  if (row.outputs.crack_dl != null && row.outputs.eps_f == null && placeOn(row, key, pos) >= solved - 1)
    return t('Renkler, çatlak başlangıcına denk gelen kayıtlı çözüm adımını gösterir; bu adım başlangıçtan biraz ileride olabilir.');
  const { snapped } = moment(row, key, pos, scene);
  return snapped === null ? null : t('Bu noktanın 3D kaydı yok; en yakın kayıtlı an gösteriliyor ({an}).', { an: an(snapped) });
}

/** Two or three steps of 1, 2 or 5 × 10ⁿ from the first round value on. */
export function ticks(lo: number, hi: number): number[] {
  if (!(hi > lo)) return [lo];
  const raw = (hi - lo) / 3, ten = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((n) => n * ten).find((s) => s >= raw * (1 - 1e-9))!;
  const out: number[] = [];
  for (let i = Math.ceil(lo / step - 1e-9); i * step <= hi + step * 1e-9; i++) out.push(Number((i * step).toPrecision(6)));
  return out;
}

const PIECES = 500;
/** An SVG path. A long record keeps the lowest and highest point of every piece, so no peak is lost. */
export function linePath(points: Point[], x: (v: number) => number, y: (v: number) => number): string {
  let kept = points;
  if (points.length > 2 * PIECES) {
    const ids = new Set([0, points.length - 1]);
    const size = points.length / PIECES;
    for (let p = 0; p < PIECES; p++) {
      let lo = Math.floor(p * size), hi = lo;
      for (let i = lo; i < Math.floor((p + 1) * size); i++) {
        if (points[i][1] < points[lo][1]) lo = i;
        if (points[i][1] > points[hi][1]) hi = i;
      }
      ids.add(lo).add(hi);
    }
    kept = [...ids].sort((a, b) => a - b).map((i) => points[i]);
  }
  const at = (v: number) => Number(v.toFixed(2));
  return kept.length ? `M${kept.map((p) => `${at(x(p[0]))} ${at(y(p[1]))}`).join('L')}` : '';
}
