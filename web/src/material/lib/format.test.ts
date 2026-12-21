import { describe, expect, it } from 'vitest';
import { gpa, mpa, num, pct } from './format';

describe('format', () => {
  it('num uses decimal comma', () => expect(num(1.5, 1)).toBe('1,5'));
  it('num null is dash', () => expect(num(null, 1)).toBe('—'));
  it('gpa converts MPa to GPa, 1 digit', () => expect(gpa(200448)).toBe('200,4'));
  it('pct converts fraction to percent, 1 digit', () => expect(pct(0.2263)).toBe('22,6'));
  it('mpa has 0 digits', () => expect(mpa(412.6)).toBe('413'));
});
