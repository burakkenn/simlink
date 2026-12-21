import { describe, it, expect } from 'vitest';
import type { AnalyzeResult } from '../lib/api';
import { engFigure } from './eng';
import { extFigure } from './ext';
import { trueFigure } from './true';
import type { ChartColors } from './theme';

const colors: ChartColors = { s1: '#0f9d87', s2: '#c8741f', s3: '#4a5fc1', ink: '#141a22', muted: '#5f6b7a',
  grid: '#e9edf2', axis: '#c3cbd5', card: '#ffffff' };

const strain = Array.from({ length: 60 }, (_, i) => i * 0.0005);
const stress = strain.map((e) => Math.min(200000 * e, 300 + (e - 0.0015) * 1000));
const sample = (brittle: boolean): AnalyzeResult => ({
  results: { E: 200000, r2: 0.99, rp02: brittle ? null : 300, uts: 320, ag: 0.02, af: 0.03, n: 0.1, upper_yield: null, lower_yield: null },
  brittle, auto_range: [30, 200], stress_max: 320,
  charts: {
    eng: { strain, stress },
    elastic: { E: 200000, intercept: 0, range: [30, 200] },
    yield: brittle ? null : { strain: 0.0035, stress: 300 },
    uts: { strain: 0.0295, stress: 320 },
    true: { eps_p: [0.001, 0.01, 0.02], sigma_p: [300, 310, 320] },
    models: [{ model: 'Hollomon', params: {}, r2: 0.99, x: [0.001, 0.02], y: [300, 320] }],
    ext: { alpha: 0.5, alpha_source: 'varsayılan', eps_end: 0.02, sig_end: 320, fracture: [0.1, 400],
      x: [0.02, 0.05, 0.1], swift: [320, 350, 380], voce: [320, 340, 360], used: [320, 345, 370] },
  },
  table: [], notes: [],
}) as unknown as AnalyzeResult;

describe('engFigure', () => {
  it('marks where the extensometer stopped, and nothing when it did not', () => {
    const r = sample(false);
    expect(engFigure(r, [40, 180], colors).layout.shapes.some((s: any) => s.type === 'line')).toBe(false);
    (r.charts.eng as any).stitch_strain = 0.02;
    const f = engFigure(r, [40, 180], colors);
    const line = f.layout.shapes.find((s: any) => s.type === 'line');
    expect(line.x0).toBeCloseTo(2, 6);
    expect(f.layout.annotations.some((a: any) => String(a.text).includes('gerinim verisinin'))).toBe(true);
  });

  it('has E line, offset line, band shapes at the range and two leader annotations', () => {
    const f = engFigure(sample(false), [40, 180], colors);
    const names = f.data.map((t) => t.name);
    expect(names).toContain('E doğrusu');
    expect(names).toContain('%0,2 offset');
    const bands = f.layout.shapes.filter((s: any) => s.y0 === 40 && s.y1 === 180);
    expect(bands).toHaveLength(2); // main + inset
    expect(bands.map((s: any) => s.yref)).toEqual(['y', 'y2']);
    expect(f.layout.annotations.filter((a: any) => a.showarrow === true)).toHaveLength(2);
    expect(f.layout.hoverdistance).toBe(8);
    expect(f.layout.xaxis2.range[1]).toBeCloseTo(3 * 0.35, 6);
  });

  it('brittle: no offset trace, no Rp annotation, inset is 1 %', () => {
    const f = engFigure(sample(true), [40, 180], colors);
    expect(f.data.map((t) => t.name)).not.toContain('%0,2 offset');
    const arrows = f.layout.annotations.filter((a: any) => a.showarrow === true);
    expect(arrows).toHaveLength(1);
    expect(arrows[0].text).toMatch(/^UTS/);
    expect(f.layout.annotations.some((a: any) => String(a.text).startsWith('Rp'))).toBe(false);
    expect(f.layout.xaxis2.range).toEqual([0, 1]);
  });
});

describe('other figures', () => {
  it('trueFigure has measured + model traces; extFigure null without extension', () => {
    expect(trueFigure(sample(false), colors).data.map((t) => t.name)).toEqual(['Deneyden türetilen', 'Hollomon']);
    const r = sample(false); r.charts.ext = null;
    expect(extFigure(r, colors)).toBeNull();
    const e = extFigure(sample(false), colors)!;
    expect(e.data.some((t) => t.name === "Kopma (Z'den tahmin)")).toBe(true);
    expect(e.layout.annotations[0].text).toBe('UTS → tahmin');
  });
});
