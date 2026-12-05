/** Plain numbers (39740, not 3.974e+04); small ones with 4 significant digits. Same rule as v1. */
export function fmt(v: unknown): string {
  if (v === null || v === undefined) return '';
  if (typeof v !== 'number') return String(v);
  if (!Number.isFinite(v)) return '';
  if (Number.isInteger(v) || (Math.abs(v) >= 1000 && Math.abs(v) < 1e9)) return v.toFixed(0);
  return String(Number(v.toPrecision(4)));
}
