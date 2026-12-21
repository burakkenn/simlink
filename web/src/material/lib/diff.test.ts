import { describe, expect, it } from 'vitest';
import { changedKeys } from './diff';

const base = { E: 200000, r2: 0.999, rp02: 250, uts: 400, ag: 0.2, af: 0.3, n: 0.2, upper_yield: null, lower_yield: null };

describe('changedKeys', () => {
  it('only E changed', () => {
    expect(changedKeys(base, { ...base, E: 210000 })).toEqual(new Set(['E']));
  });
  it('first result flashes nothing', () => {
    expect(changedKeys(null, base).size).toBe(0);
  });
  it('tiny float noise is ignored', () => {
    expect(changedKeys(base, { ...base, uts: 400 + 1e-12 }).size).toBe(0);
  });
  it('null to number counts as changed', () => {
    expect(changedKeys(base, { ...base, rp02: null })).toEqual(new Set(['rp02']));
  });
});
