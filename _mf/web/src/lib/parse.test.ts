import { it, expect } from 'vitest';
import { parseNum } from './parse';

it('parses blank, comma decimals and partial input', () => {
  expect(parseNum('')).toBeNull();
  expect(parseNum('  ')).toBeNull();
  expect(parseNum('12,5')).toBe(12.5);
  expect(parseNum('12.5')).toBe(12.5);
  expect(parseNum('-')).toBeUndefined();
  expect(parseNum('1e')).toBeUndefined();
  expect(parseNum('abc')).toBeUndefined();
});
