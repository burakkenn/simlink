/** The two handles of the E range on the curve: where they stand and what a drag or a key makes of the range. */
import { nudge, type Handle, type Range } from './range';

type Point = [number, number];

/** The range after `handle` was dragged to `stress`: whole MPa, inside 0…max, never past the other handle. */
export function dragRange(range: Range, handle: Handle, stress: number, max: number): Range {
  return nudge(range, handle, stress - range[handle === 'lo' ? 0 : 1], max);
}

const STEPS: Record<string, number> = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1, PageUp: 10, PageDown: -10, Home: -Infinity, End: Infinity };

/** The range after a key on a handle; null: the key is not for it. */
export function keyRange(range: Range, handle: Handle, e: Pick<KeyboardEvent, 'key' | 'shiftKey' | 'ctrlKey' | 'altKey' | 'metaKey'>, max: number): Range | null {
  const step = STEPS[e.key];
  if (!step || e.ctrlKey || e.altKey || e.metaKey) return null;
  return nudge(range, handle, e.shiftKey && e.key.startsWith('Arrow') ? step * 10 : step, max);
}

/** Index of the first point at or over `stress`; -1: the curve does not get there. */
const reach = (stress: number[], s: number) => stress.findIndex((v) => v >= s);

/** Where the curve reaches a stress for the first time (between two points in proportion); over the top: the highest point. */
export function stressAt(strain: number[], stress: number[], s: number): Point | null {
  if (!stress.length) return null;
  const i = reach(stress, s);
  if (i < 0) {
    const top = stress.reduce((m, v, k) => (v > stress[m] ? k : m), 0);
    return [strain[top], stress[top]];
  }
  if (i === 0) return [strain[0], stress[0]];
  const part = (s - stress[i - 1]) / (stress[i] - stress[i - 1]);
  return [strain[i - 1] + part * (strain[i] - strain[i - 1]), s];
}

/** The curve between the two stresses of the range. */
export function piece(strain: number[], stress: number[], [lo, hi]: Range): Point[] {
  const a = stressAt(strain, stress, lo), b = stressAt(strain, stress, hi);
  if (!a || !b) return [];
  const from = reach(stress, lo), to = reach(stress, hi);
  const mid: Point[] = [];
  for (let i = from; i >= 0 && i < (to < 0 ? stress.length : to); i++) if (stress[i] > lo && strain[i] <= b[0]) mid.push([strain[i], stress[i]]);
  return [a, ...mid, b];
}

/** Screen heights of the handles (y grows downwards, so `lo` is the larger one), at least `gap` apart and inside top…bottom. */
export function apart(lo: number, hi: number, gap: number, top: number, bottom: number): Point {
  if (lo - hi >= gap) return [lo, hi];
  const mid = Math.min(Math.max((lo + hi) / 2, top + gap / 2), bottom - gap / 2);
  return [mid + gap / 2, mid - gap / 2];
}
