import { describe, it, expect } from 'vitest';
import { area, roundArea } from './area';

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
