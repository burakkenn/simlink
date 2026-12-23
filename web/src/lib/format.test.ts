import { describe, it, expect } from 'vitest';
import { fmt, pct } from './format';

describe('fmt', () => {
  it('prints numbers plainly', () => {
    expect(fmt(39740.2)).toBe('39740');
    expect(fmt(2.5163)).toBe('2.516');
    expect(fmt(0.001234)).toBe('0.001234');
    expect(fmt(10)).toBe('10');
    expect(fmt(-0.26)).toBe('-0.26');
  });
  it('blank for missing, strings unchanged', () => {
    expect(fmt(null)).toBe('');
    expect(fmt(undefined)).toBe('');
    expect(fmt('tamam')).toBe('tamam');
  });
});

describe('pct', () => {
  it('two decimals at most, no sign, and a tiny difference is not called zero', () => {
    expect([0.1394, -0.9177, 1.5, 12, 0, 0.0007].map(pct)).toEqual(['0,14', '0,92', '1,5', '12', '0', '<0,01']);
  });
});
