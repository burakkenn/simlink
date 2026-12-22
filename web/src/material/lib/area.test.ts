import { describe, it, expect } from 'vitest';
import { area, roundArea, sameArea } from './area';

describe('area', () => {
  it('flat: width × thickness', () => {
    expect(area('flat', 6.15, 3.2)).toBeCloseTo(19.68, 6);
  });
  it('round: π·d²/4', () => {
    expect(area('round', 5)).toBeCloseTo(19.635, 3);
  });
  it('missing or non-positive inputs give nothing', () => {
    expect(area('flat', 6, null)).toBeNull();
    expect(area('flat', 0, 3)).toBeNull();
    expect(area('round', undefined)).toBeNull();
    expect(area('round', -2)).toBeNull();
  });
  it('rounds to 4 significant digits', () => {
    expect(roundArea(19.634954)).toBe(19.63);
    expect(roundArea(125.66370)).toBe(125.7);
  });
});

describe('sameArea', () => {
  it('an area saved rounded is the same as the exact one; other values are not', () => {
    expect(sameArea(78.54, area('round', 10))).toBe(true);
    expect(sameArea(area('round', 10), 78.54)).toBe(true);
    expect(sameArea(null, null)).toBe(true);
    expect(sameArea(78.54, null)).toBe(false);
    expect(sameArea(78.541, 78.542)).toBe(false);
    expect(sameArea(area('round', 10), area('round', 10.0001))).toBe(false);
  });
});
