/** Cross-section area in mm²: round = π·d²/4, flat = width × thickness. null until the inputs make sense. */
export function area(shape: 'round' | 'flat', a: number | null | undefined, b?: number | null): number | null {
  if (a === null || a === undefined || !(a > 0)) return null;
  if (shape === 'round') return (Math.PI * a * a) / 4;
  if (b === null || b === undefined || !(b > 0)) return null;
  return a * b;
}

/** The same area although one of them was saved rounded (the app sent the rounded value before it sent the exact one). */
export const sameArea = (a: number | null, b: number | null): boolean =>
  a === b || (a !== null && b !== null && (a === roundArea(b) || b === roundArea(a)));

/** Rounded for the A₀ box: 4 significant digits is far below the measuring error of a caliper. */
export const roundArea = (v: number): number => Number(v.toPrecision(4));
