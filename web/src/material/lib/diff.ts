import type { AnalyzeResult } from './api';

export type Results = AnalyzeResult['results'];

const differs = (a: number | null, b: number | null, tol: number): boolean => {
  if (a === null || b === null) return a !== b;
  return Math.abs(a - b) > tol * Math.max(1, Math.abs(a), Math.abs(b));
};

/** Result keys whose value changed between two analyses (drives the 900 ms row flash). First result: none. */
export function changedKeys(prev: Results | null, next: Results, tol = 1e-9): Set<string> {
  const out = new Set<string>();
  if (!prev) return out;
  for (const k of Object.keys(next) as (keyof Results)[]) {
    const a = prev[k], b = next[k];
    if (typeof a === 'boolean' || typeof b === 'boolean' || a === undefined || b === undefined) {
      if (a !== b) out.add(k);
    } else if (differs(a as number | null, b as number | null, tol)) out.add(k); // the string-valued E_source is never compared
  }
  return out;
}
