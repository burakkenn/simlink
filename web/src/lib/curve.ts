/** The small curve of the result: its points in the units of the full chart, its axes and the reading under the scrubber. */
import type { CaseRow, TemplateKey } from './api';
import { short } from './format';
import { t } from './i18n.svelte';
import { isTensile } from './view';

export type Point = [number, number];
/** Points in the units of the axes: N becomes kN where the chart shows a force. */
export const inUnits = (points: Point[], key: TemplateKey): Point[] => (key === 'notched' ? points.map(([x, y]) => [x, y / 1000]) : points);

export function shownCurve(row: CaseRow, key: TemplateKey): Point[] {
  return key === 'plate' ? [] : inUnits((isTensile(key) ? row.outputs.eng_curve : row.outputs.curve) ?? [], key);
}

export const readout = ([x, y]: Point, key: TemplateKey): string =>
  isTensile(key) ? t('gerinim {x}, {y} MPa', { x: short(x), y: short(y) }) : `${short(x)} mm, ${short(y)} kN`;

/** Where the 3D stands for a scrubber at `pos` (null: the end): an index on outputs.curve; the plate: its load, 0–1. */
export function stageLoad(row: CaseRow, key: TemplateKey, pos: number | null): number {
  if (key === 'plate') return pos === null ? 1 : pos / 100;
  if (pos === null) return Infinity;
  const shown = shownCurve(row, key).length, solved = row.outputs.curve?.length ?? shown;
  return shown === solved || shown < 2 ? pos : (pos * (solved - 1)) / (shown - 1);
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
