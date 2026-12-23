import { symHtml } from '../../lib/sym';
import type { AnalyzeResult } from '../lib/api';
import { mpa } from '../lib/format';
import { t } from '../../lib/i18n.svelte';
import { axis, axisNames, baseLayout, dot, measured, SANS, sdBand, withAlpha, type ChartColors } from './theme';

export interface Figure { data: Record<string, any>[]; layout: Record<string, any> }

/** The elastic region, up to three times the yield strain (1 % when brittle), in the units of the axes. */
export function elasticView(result: AnalyzeResult): { x: [number, number]; y: [number, number] } {
  const { eng, yield: yld } = result.charts;
  if (!result.brittle && yld) return { x: [0, 3 * yld.strain * 100], y: [0, 1.2 * yld.stress] };
  const low = (eng.stress as number[]).filter((_, i) => eng.strain[i] * 100 <= 1);
  return { x: [0, 1], y: [0, low.reduce((m, v) => Math.max(m, v), 1) * 1.1] };
}

const lines = (x: number[], y: number[], name: string, color: string, width: number, dash: string | undefined, extra: Record<string, any> = {}) => ({
  x, y, name, mode: 'lines', line: { color, width, ...(dash ? { dash } : {}) }, hoverinfo: 'skip', ...extra,
});

/** Engineering curve with E line, 0.2 % offset and the marks of yield and the highest stress. */
export function engFigure(result: AnalyzeResult, c: ChartColors): Figure {
  const ch = result.charts;
  const brittle = result.brittle;
  const E: number = ch.elastic.E, b: number = ch.elastic.intercept ?? 0;
  const xs: number[] = ch.eng.strain.map((v: number) => v * 100);
  const ys: number[] = ch.eng.stress;
  const yld = brittle ? null : ch.yield;
  const uts = ch.uts;

  // E line: sigma = E*eps + b, up to 1.2 Rp (UTS when brittle).
  const top = yld ? 1.2 * yld.stress : uts.stress;
  const eAt = (s: number) => ((s - b) / E) * 100;
  const e0 = Math.max(eAt(0), 0);
  const eLine = [e0, eAt(top)];
  const eLineY = eLine.map((x) => E * (x / 100) + b);
  const others: Record<string, any>[] = (ch.others ?? []).map((o: any, i: number) =>
    lines(o.strain.map((v: number) => v * 100), o.stress, t('Numuneler'), withAlpha(c.muted, 0.75), 1.2, undefined,
      { showlegend: i === 0, legendgroup: 'others' }));
  const main = { x: xs, y: ys, name: result.stats ? t('Ortalama') : t('Ölçüm'), mode: 'lines', line: measured(c), hoverinfo: 'none', legendrank: 1 };
  const data: Record<string, any>[] = [...others, ...sdBand(c, xs, ys, ch.eng.sd), lines(eLine, eLineY, t('E doğrusu'), c.s3, 1.5, 'dash')];

  let off: [number[], number[]] | null = null;
  if (yld) {
    const ox = [eAt(0) + 0.2, eAt(top) + 0.2];
    off = [ox, ox.map((x) => E * (x / 100 - 0.002) + b)];
    data.push(lines(off[0], off[1], t('%0,2 offset'), c.s2, 1.5, 'dot'));
  }
  data.push(main); // over the thin lines
  const pts = brittle ? [{ x: uts.strain * 100, y: uts.stress, t: 'UTS' }]
    : [{ x: yld.strain * 100, y: yld.stress, t: symHtml('Rp0.2') }, { x: uts.strain * 100, y: uts.stress, t: 'UTS' }];
  data.push({ x: pts.map((p) => p.x), y: pts.map((p) => p.y), name: brittle ? 'UTS' : symHtml('Rp0.2 / UTS'), mode: 'markers',
    marker: dot(c), hoverinfo: 'none', showlegend: false });

  const xEnd = [xs, ...others.map((o) => o.x)].map((x) => Math.max(...x)).reduce((m, v) => Math.max(m, v), 0.1) * 1.03;
  const layout = baseLayout(c);
  layout.xaxis = axis(c, { range: [0, xEnd] });
  layout.shapes = [];
  const label = (ad: string, v: number) => `${result.stats ? t('Ort. {ad}', { ad }) : ad} ${mpa(v)} MPa`;
  /** a value written beside its mark */
  const mark = (x: number, y: number, text: string, size: number, more: Record<string, any>) =>
    ({ x, y, xref: 'x', yref: 'y', text, showarrow: false, bgcolor: c.bg, borderpad: 3, font: { family: SANS, size, color: c.ink }, ...more });
  /** the highest and the lowest of all curves and of the band over a part of the strain axis: a value stands clear of them */
  const sd: number[] = ch.eng.sd ?? [];
  const curves: { x: number[]; hi: number[]; lo: number[] }[] = [{ x: xs, hi: ys.map((v, i) => v + (sd[i] ?? 0)), lo: ys.map((v, i) => v - (sd[i] ?? 0)) },
    ...others.map((o) => ({ x: o.x, hi: o.y, lo: o.y }))];
  /** one curve without a band: its values have nothing to stand clear of and stay at their marks */
  const alone = !others.length && !sd.length;
  // room over the highest of them for its value
  const highest = alone ? uts.stress : curves.reduce((m, k) => k.hi.reduce((n, v) => Math.max(n, v), m), uts.stress);
  layout.yaxis = axis(c, { range: [0, highest * 1.15] });
  const limit = (side: 'hi' | 'lo', from: number, to: number, start: number) =>
    curves.reduce((m, k) => k[side].reduce((n, v, i) => (k.x[i] < from || k.x[i] > to ? n : side === 'hi' ? Math.max(n, v) : Math.min(n, v)), m), start);
  const st: number | null = ch.eng.stitch_strain ?? null;
  if (st !== null) {
    layout.shapes.push({ type: 'line', xref: 'x', yref: 'paper', x0: st * 100, x1: st * 100, y0: 0, y1: 1,
      line: { color: c.muted, width: 1, dash: 'dash' } });
  }
  const far = (uts.strain * 100) / xEnd; // near an edge the text goes to the free side
  const x = uts.strain * 100, side = far > 0.8 ? 'right' : far < 0.2 ? 'left' : 'center';
  const w = 0.36 * xEnd; // about as wide as the text on the narrowest chart
  const [from, to] = side === 'right' ? [x - w, x + w / 20] : side === 'left' ? [x - w / 20, x + w] : [x - w / 2, x + w / 2];
  layout.annotations = [
    ...axisNames(c, t('uzama, %'), t('Mühendislik gerilmesi, MPa')),
    ...(st !== null ? [{ x: st * 100, y: 1, xref: 'x', yref: 'paper', yanchor: 'bottom', xanchor: st * 100 > xEnd / 2 ? 'right' : 'left', showarrow: false,
      text: t('gerinim verisinin tahminî geçişi → travers yer değiştirmesi'), font: { family: SANS, size: 12, color: c.muted } }] : []),
    ...(yld ? [mark(yld.strain * 100, alone ? yld.stress : limit('lo', yld.strain * 100, yld.strain * 100 + w, yld.stress), symHtml(label(t('Rp0,2'), yld.stress)), 14, { xanchor: 'left', yanchor: 'top', xshift: 12, yshift: -6 })] : []),
    mark(x, limit('hi', from, to, uts.stress), `<b>${label(t('en yüksek'), uts.stress)}</b>`, 16,
      { xanchor: side, yanchor: 'bottom', yshift: 9 }),
  ];
  return { data, layout };
}
