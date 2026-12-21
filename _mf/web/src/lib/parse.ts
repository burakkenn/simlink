/** '' -> null (blank), '12,5' -> 12.5, unparseable partial input ('-', '1e') -> undefined. */
export function parseNum(s: string): number | null | undefined {
  const t = s.trim().replace(',', '.');
  if (t === '') return null;
  const v = Number(t);
  return Number.isFinite(v) ? v : undefined;
}
