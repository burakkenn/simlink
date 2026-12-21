import { it, expect } from 'vitest';
import { clampRange, nudge } from './range';

it('clampRange returns integer, ordered values with a 1 MPa gap inside [0, max]', () => {
  expect(clampRange([50, 40], 300)).toEqual([40, 50]);
  expect(clampRange([40, 40], 300)).toEqual([40, 41]);
  expect(clampRange([10.4, 99.6], 300)).toEqual([10, 100]);
  expect(clampRange([-5, 400], 300)).toEqual([0, 300]);
  expect(clampRange([300, 300], 300)).toEqual([299, 300]);
  expect(clampRange([0, 0], 300)).toEqual([0, 1]);
});

it('nudge moves one handle and keeps the gap and bounds', () => {
  expect(nudge([40, 160], 'lo', +10, 300)).toEqual([50, 160]);
  expect(nudge([40, 160], 'hi', -10, 300)).toEqual([40, 150]);
  expect(nudge([40, 41], 'lo', +1, 300)).toEqual([40, 41]);
  expect(nudge([40, 41], 'hi', -1, 300)).toEqual([40, 41]);
  expect(nudge([0, 100], 'lo', -10, 300)).toEqual([0, 100]);
  expect(nudge([40, 295], 'hi', +10, 300)).toEqual([40, 300]);
});
