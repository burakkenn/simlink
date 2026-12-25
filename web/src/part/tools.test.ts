import { describe, expect, it } from 'vitest';
import { TOOLS, whyNot, type Case } from './tools';

const all = (q: Partial<Case>) => TOOLS.map((l) => whyNot(l.id, { bodies: false, range: false, loads: ['N'], weight: false, play: false, yields: true, ...q }));

describe('the tools beside the part', () => {
  it('one part, one force and a yield stress: every one of them works', () => expect(all({})).toEqual([null, null, null, null]));
  it('four loads: the two that turn the load do not', () => expect(all({ loads: ['N', 'N', 'N', 'N'] })).toEqual(['loads', 'loads', null, null]));
  it('a pressure cannot be turned', () => expect(all({ loads: ['MPa'] })).toEqual(['pressure', 'pressure', null, null]));
  it('its own weight, alone or with a load: only the doctor', () => {
    expect(all({ weight: true })).toEqual(['weight', 'weight', null, 'weight']);
    expect(all({ weight: true, loads: [] })).toEqual(['weight', 'weight', null, 'weight']);
  });
  it('with play in the pin the stress is not in step with the force', () => expect(all({ play: true })).toEqual(['play', 'play', null, 'play']));
  it('without a yield stress only the load can be turned', () => expect(all({ yields: false })).toEqual([null, 'yield', 'yield', 'yield']));
  it('an assembly or a range of sizes: none', () => {
    expect(all({ bodies: true })).toEqual(Array(4).fill('bodies'));
    expect(all({ range: true })).toEqual(Array(4).fill('range'));
  });
});
