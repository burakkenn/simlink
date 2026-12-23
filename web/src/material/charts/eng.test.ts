import { describe, it, expect } from 'vitest';
import type { AnalyzeResult } from '../lib/api';
import { elasticView, engFigure } from './eng';
import { extFigure } from './ext';
import { trueFigure } from './true';
import type { ChartColors } from './theme';

const colors: ChartColors = { s1: '#0f9d87', s2: '#c8741f', s3: '#4a5fc1', ink: '#141a22', muted: '#5f6b7a',
  grid: '#e9edf2', axis: '#c3cbd5', card: '#ffffff', bg: '#bfe3d7' };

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
  const texts = (f: { layout: Record<string, any> }) => f.layout.annotations.map((a: any) => String(a.text));

  it('marks where the extensometer stopped, and nothing when it did not', () => {
    const r = sample(false);
    expect(engFigure(r, colors).layout.shapes.some((s: any) => s.type === 'line')).toBe(false);
    (r.charts.eng as any).stitch_strain = 0.02;
    const f = engFigure(r, colors);
    const line = f.layout.shapes.find((s: any) => s.type === 'line');
    expect(line.x0).toBeCloseTo(2, 6);
    expect(texts(f).some((t: string) => t.includes('gerinim verisinin'))).toBe(true);
  });

  it('has the E line, the offset line, and names yield and the highest stress', () => {
    const f = engFigure(sample(false), colors);
    const names = f.data.map((t) => t.name);
    expect(names).toContain('E doğrusu');
    expect(names).toContain('%0,2 offset');
    expect(texts(f)).toContain('<b>en yüksek 320 MPa</b>');
    expect(texts(f).some((t: string) => t.startsWith('R<sub>') && t.endsWith('300 MPa'))).toBe(true);
    expect(texts(f)).toEqual(expect.arrayContaining(['Mühendislik gerilmesi, MPa', 'uzama, %']));
    expect(f.layout.hoverdistance).toBe(8);
  });

  it('an average says so at its marks', () => {
    const r = sample(false); (r as any).stats = { n_specimens: 3, sd: {} };
    expect(texts(engFigure(r, colors))).toContain('<b>Ort. en yüksek 320 MPa</b>');
  });

  it('the values stand on the ground colour, clear of every specimen and of the band', () => {
    const r = sample(false); (r as any).stats = { n_specimens: 2, sd: {} };
    (r.charts as any).others = [1.1, 0.9].map((k) => ({ strain, stress: stress.map((s) => s * k) }));
    (r.charts.eng as any).sd = stress.map((s) => s * 0.12);
    const all = engFigure(r, colors).layout.annotations as any[];
    const top = all.find((a) => a.text.includes('en yüksek')), low = all.find((a) => a.text.includes('R<sub>'));
    expect(top.y).toBeGreaterThanOrEqual(320 * 1.12 - 5); // over the upper edge of the band
    expect(low.y).toBeLessThanOrEqual(300 * 0.88 + 5); // under its lower edge
    for (const a of [top, low]) expect(a).toMatchObject({ bgcolor: colors.bg, borderpad: 3 });
    // one specimen: beside its own mark, as before
    const one = engFigure(sample(false), colors).layout.annotations as any[];
    expect(one.find((a) => a.text.includes('en yüksek')).y).toBeCloseTo(Math.max(...stress), 0);
    expect(one.find((a) => a.text.includes('R<sub>')).y).toBeCloseTo(300, 0);
  });

  it('one specimen: the yield value stays at its mark, also over a yield drop', () => {
    const r = sample(false);
    (r.charts.eng as any).stress = stress.map((s, i) => (i > 8 && i < 14 ? 260 : s)); // lower yield
    const all = engFigure(r, colors).layout.annotations as any[];
    expect(all.find((a) => a.text.includes('R<sub>')).y).toBe(300);
  });

  it('a very wide band stays in the plot, with the highest value over it', () => {
    const r = sample(false); (r as any).stats = { n_specimens: 2, sd: {} };
    (r.charts.eng as any).sd = stress.map((s) => s * 0.4);
    const f = engFigure(r, colors), top = f.layout.annotations.find((a: any) => a.text.includes('en yüksek'));
    expect(f.layout.yaxis.range[1]).toBeGreaterThanOrEqual(top.y * 1.14);
    // a narrow one changes nothing worth seeing, and one specimen has the range it had
    expect(engFigure(sample(false), colors).layout.yaxis.range).toEqual([0, 320 * 1.15]);
  });

  it('brittle: no offset line and no yield mark', () => {
    const f = engFigure(sample(true), colors);
    expect(f.data.map((t) => t.name)).not.toContain('%0,2 offset');
    expect(texts(f)).toContain('<b>en yüksek 320 MPa</b>');
    expect(texts(f).some((t: string) => t.startsWith('R<sub>'))).toBe(false);
  });

  it('the close-up of the elastic region: three times the yield strain, 1 % when brittle', () => {
    const v = elasticView(sample(false));
    expect(v.x[1]).toBeCloseTo(3 * 0.35, 6);
    expect(v.y).toEqual([0, 1.2 * 300]);
    expect(elasticView(sample(true)).x).toEqual([0, 1]);
  });
});

describe('other figures', () => {
  it('trueFigure has measured + model traces; extFigure null without extension', () => {
    expect(trueFigure(sample(false), colors).data.map((t) => t.name)).toEqual(['Deneyden türetilen', 'Hollomon']);
    const r = sample(false); r.charts.ext = null;
    expect(extFigure(r, colors)).toBeNull();
    const e = extFigure(sample(false), colors)!;
    expect(e.data.some((t) => t.name === "Kopma (Z'den tahmin)")).toBe(true);
    expect(e.layout.annotations.map((a: any) => a.text)).toContain('UTS → tahmin');
  });
});
