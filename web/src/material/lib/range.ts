export type Range = [number, number];
export type Handle = 'lo' | 'hi';

/** Integer stress range (MPa) with 0 <= lo < hi <= max and a minimum gap of 1 MPa. */
export function clampRange([a, b]: Range, max: number): Range {
  const top = Math.max(1, Math.floor(max));
  const x = Math.round(a);
  const y = Math.round(b);
  const lo = Math.min(Math.max(Math.min(x, y), 0), top - 1);
  const hi = Math.min(Math.max(Math.max(x, y), lo + 1), top);
  return [lo, hi];
}

/** Moves one handle by `delta` MPa; it stops at the other handle (1 MPa gap) and at 0 / max. */
export function nudge([lo, hi]: Range, handle: Handle, delta: number, max: number): Range {
  const top = Math.max(1, Math.floor(max));
  if (handle === 'lo') return [Math.min(Math.max(Math.round(lo + delta), 0), Math.min(hi, top) - 1), hi];
  return [lo, Math.min(Math.max(Math.round(hi + delta), lo + 1), top)];
}
