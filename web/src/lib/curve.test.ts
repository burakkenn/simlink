import { afterEach, describe, expect, it } from 'vitest';
import type { CaseRow } from './api';
import type { JobStatus } from './api';
import { chartHeight, linePath, readParts, readout, sceneGap, shownCurve, stageLoad, testLines, ticks } from './curve';
import { showLang } from './i18n.svelte';

const row = (outputs: Record<string, unknown>) => ({ params: {}, status: 'tamam', outputs, flags: [] }) as unknown as CaseRow;
afterEach(() => showLang('tr'));

describe('the curve on the result', () => {
  it('has the axes of the full chart: mm and kN with a notch, strain and MPa without', () => {
    expect(shownCurve(row({ curve: [[0, 0], [0.42, 21300]] }), 'notched')).toEqual([[0, 0], [0.42, 21.3]]);
    expect(shownCurve(row({ curve: [[0, 0], [5, 100]], eng_curve: [[0, 0], [0.1, 400]] }), 'tensile')).toEqual([[0, 0], [0.1, 400]]);
    expect(shownCurve(row({ kt_net: 2 }), 'plate')).toEqual([]);
    expect(shownCurve(row({}), 'flat')).toEqual([]);
  });
  it('reads a point aloud with its units', () => {
    expect(readout([0.42, 21.3], 'notched')).toBe('0,42 mm, 21,3 kN');
    expect(readout([0.14213, 412.34], 'tensile')).toBe('gerinim 0,142, 412 MPa');
    showLang('en');
    expect(readout([0.42, 21.3], 'notched')).toBe('0.42 mm, 21.3 kN');
  });
  it('the reading in parts: name, value and unit of each axis', () => {
    expect(readParts([0.0503, 451.2], 'tensile')).toEqual([{ name: 'Gerinim', value: '0,0503', unit: '' }, { name: 'Gerilme', value: '451', unit: 'MPa' }]);
    expect(readParts([0.0503, 451.2], 'flat')).toEqual(readParts([0.0503, 451.2], 'tensile'));
    expect(readParts([0.42, 21.34], 'notched')).toEqual([{ name: 'Uzama', value: '0,42', unit: 'mm' }, { name: 'Kuvvet', value: '21,3', unit: 'kN' }]);
    expect(readParts(40, 'plate')).toEqual([{ name: 'Yük', value: '%40', unit: '' }]);
    showLang('en');
    expect(readParts([0.0503, 451.2], 'flat')).toEqual([{ name: 'Strain', value: '0.0503', unit: '' }, { name: 'Stress', value: '451', unit: 'MPa' }]);
    expect(readParts([0.42, 21.34], 'notched')).toEqual([{ name: 'Extension', value: '0.42', unit: 'mm' }, { name: 'Force', value: '21.3', unit: 'kN' }]);
    expect(readParts(40, 'plate')).toEqual([{ name: 'Load', value: '40%', unit: '' }]);
  });
  it('the scrubber drives the 3D by the index of outputs.curve', () => {
    const r = row({ curve: [[0, 0], [1, 1], [2, 2]], eng_curve: [[0, 0], [1, 1], [2, 2]] });
    expect(stageLoad(r, 'tensile', 1, null)).toBe(1);
    expect(stageLoad(r, 'tensile', null, null)).toBe(2);
    expect(stageLoad(row({}), 'tensile', null, null)).toBe(Infinity);
    // curves of different length: the same share of the way
    expect(stageLoad(row({ curve: [[0, 0], [1, 1], [2, 2]], eng_curve: [[0, 0], [1, 1], [2, 2], [3, 3], [4, 4]] }), 'tensile', 2, null)).toBe(1);
  });
  it('the plate has a load from 0 to 100 %', () => {
    expect(stageLoad(row({}), 'plate', 40, null)).toBe(0.4);
    expect(stageLoad(row({}), 'plate', null, null)).toBe(1);
  });
});

describe('the real tests beside the curve', () => {
  const line = (n: number): [number, number][] => [[0, 0], [n, n]];
  const job = (over: Partial<JobStatus>) => over as JobStatus;
  it('an averaged material: every specimen counts, the mean is not one of them', () => {
    const three = [1, 2, 3].map((n) => ({ name: `${n}.csv`, points: line(n) }));
    expect(testLines(job({ test_curve: line(9), specimen_curves: three }), 'tensile')).toEqual({ tests: [line(1), line(2), line(3)], mean: line(9) });
  });
  it('one test is one test', () => {
    expect(testLines(job({ test_curve: line(1) }), 'flat')).toEqual({ tests: [line(1)], mean: null });
    expect(testLines(job({ test_curve: line(1), specimen_curves: [] }), 'flat')).toEqual({ tests: [line(1)], mean: null });
    expect(testLines(job({ test_curve: null }), 'tensile')).toEqual({ tests: [], mean: null });
    expect(testLines(null, 'tensile')).toEqual({ tests: [], mean: null });
  });
  it('a notched run has its comparison tests, in kN', () => {
    expect(testLines(job({ test_curves: [{ name: 'a', points: [[0, 0], [1, 2000]] }] }), 'notched')).toEqual({ tests: [[[0, 0], [1, 2]]], mean: null });
  });
});

describe('a 3D file that does not cover the curve', () => {
  const r = row({ curve: [[0, 0], [1, 1000], [2, 2000], [3, 1500]] });
  const upTo = (i: number) => ({ frames: [{ i: 1 }, { i: 2 }, { i }].slice(i === 2 ? 1 : 0) });
  it('says nothing while it does', () => {
    expect(sceneGap(r, 'notched', null, upTo(3))).toBeNull();
    expect(sceneGap(r, 'notched', 1, upTo(3))).toBeNull();
    expect(sceneGap(row({ kt_net: 2 }), 'plate', null, { frames: [{ i: 0 }] })).toBeNull();
  });
  it('ends early: past its last moment that moment stays, and it is said', () => {
    expect(sceneGap(r, 'notched', 2, upTo(2))).toBeNull();
    expect(sceneGap(r, 'notched', null, upTo(2))).toContain('2 mm, 2 kN');
  });
  it('is longer than the curve: said all the time', () => {
    expect(sceneGap(r, 'notched', 1, upTo(9))).toContain('uyuşmuyor');
  });
  it('between two moments too far apart: the nearest one is drawn, and named', () => {
    const bent = row({ curve: [[0, 0], [0.1, 9000], [0.2, 10000], [1, 12000]] }), ends = { frames: [{ i: 3 }] };
    expect(stageLoad(bent, 'notched', 2, ends)).toBe(3);
    expect(sceneGap(bent, 'notched', 2, ends)).toBe('Bu noktanın 3D kaydı yok; en yakın kayıtlı an gösteriliyor (1 mm, 12 kN).');
    expect(sceneGap(bent, 'notched', null, ends)).toBeNull();
    const tensile = row({ curve: [[0, 0], [0.4, 9000], [1, 12000]], eng_curve: [[0, 0], [0.002, 300], [0.04, 400]] });
    expect(sceneGap(tensile, 'tensile', 1, { frames: [{ i: 2 }] })).toContain('gerinim 0,04, 400 MPa');
    showLang('en');
    expect(sceneGap(bent, 'notched', 2, ends)).toBe('There is no 3D record for this point; the nearest recorded moment is shown (1 mm, 12 kN).');
  });
});

describe('the end of a curve cut at the crack', () => {
  const at = (over: object) => row({ curve: [[0, 0], [1, 1000], [2, 2000]], ...over }), all = { frames: [{ i: 1 }, { i: 2 }] };
  it('the last recorded moment may lie past the crack: said there, and only there', () => {
    const r = at({ crack_dl: 2, crack_F: 2000 });
    expect(sceneGap(r, 'notched', null, all)).toContain('biraz ileride olabilir');
    expect(sceneGap(r, 'notched', 2, all)).toContain('biraz ileride olabilir');
    expect(sceneGap(r, 'notched', 1, all)).toBeNull();
    expect(sceneGap(r, 'notched', null, { frames: [{ i: 1 }] })).toContain('son kayıtlı an');
    showLang('en');
    expect(sceneGap(r, 'notched', null, all)).toContain('slightly past');
  });
  it('a crack that did not cut the curve, or none: nothing', () => {
    expect(sceneGap(at({ crack_dl: 1.5, eps_f: 0.4 }), 'notched', null, all)).toBeNull();
    expect(sceneGap(at({ eps_max: 0.2 }), 'notched', null, all)).toBeNull();
  });
});

describe('drawing', () => {
  it('a higher window has a higher chart, within limits', () => {
    expect([600, 765, 950, 1030, 1400].map(chartHeight)).toEqual([174, 174, 248, 280, 280]);
    expect(chartHeight(800.5)).toBe(188);
  });
  it('ticks are round and inside the range', () => {
    expect(ticks(0, 24.13)).toEqual([0, 10, 20]);
    expect(ticks(0, 0.57)).toEqual([0, 0.2, 0.4]);
    expect(ticks(2, 3)).toEqual([2, 2.5, 3]);
    expect(ticks(1, 1)).toEqual([1]);
  });
  it('a long test curve is thinned but keeps its end and its peak', () => {
    const points = Array.from({ length: 5000 }, (_, i): [number, number] => [i, i === 1234 ? 9 : 1]);
    const d = linePath(points, (x) => x, (y) => y);
    expect(d.split('L').length).toBeLessThan(1300);
    expect(d).toContain('4999 1');
    expect(d).toContain('1234 9');
  });
});
