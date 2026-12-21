import { symHtml } from '../../lib/sym';
import type { AnalyzeResult } from '../lib/api';
import { mpa } from '../lib/format';
import { t } from '../../lib/i18n.svelte';
import { axis, baseLayout, dot, leader, MONO, SANS, sdBand, withAlpha, type ChartColors } from './theme';

export interface Figure { data: Record<string, any>[]; layout: Record<string, any> }

const INSET = { x: [0.56, 0.97], y: [0.1, 0.45] };

/** Light band between the two E-range stresses (in MPa), on the main axes or on the inset. */
function band(c: ChartColors, range: [number, number], inset: boolean): Record<string, any> {
  return {
    type: 'rect', layer: 'below', line: { width: 0 }, fillcolor: withAlpha(c.s1, 0.12),
    xref: inset ? 'x2 domain' : 'x domain', yref: inset ? 'y2' : 'y',
    x0: 0, x1: 1, y0: range[0], y1: range[1],
  };
}

const lines = (x: number[], y: number[], name: string, color: string, width: number, dash: string | undefined, extra: Record<string, any> = {}) => ({
  x, y, name, mode: 'lines', line: { color, width, ...(dash ? { dash } : {}) }, hoverinfo: 'skip', ...extra,
});

/** Engineering curve with E line, 0.2 % offset, Rp/UTS markers, E-range band and zoomed inset. */
export function engFigure(result: AnalyzeResult, range: [number, number], c: ChartColors): Figure {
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
    lines(o.strain.map((v: number) => v * 100), o.stress, t('Numuneler'), withAlpha(c.muted, 0.45), 1, undefined,
      { showlegend: i === 0, legendgroup: 'others' }));
  const main = { x: xs, y: ys, name: result.stats ? t('Ortalama') : t('Ölçüm'), mode: 'lines', line: { color: c.s1, width: 2.5 }, hoverinfo: 'none' };
  const data: Record<string, any>[] = [...others, ...sdBand(c, xs, ys, ch.eng.sd), main, lines(eLine, eLineY, t('E doğrusu'), c.s3, 1.5, 'dash')];

  let off: [number[], number[]] | null = null;
  if (yld) {
    const ox = [eAt(0) + 0.2, eAt(top) + 0.2];
    off = [ox, ox.map((x) => E * (x / 100 - 0.002) + b)];
    data.push(lines(off[0], off[1], t('%0,2 offset'), c.s2, 1.5, 'dot'));
  }
  const pts = brittle ? [{ x: uts.strain * 100, y: uts.stress, t: 'UTS' }]
    : [{ x: yld.strain * 100, y: yld.stress, t: symHtml('Rp0.2') }, { x: uts.strain * 100, y: uts.stress, t: 'UTS' }];
  data.push({ x: pts.map((p) => p.x), y: pts.map((p) => p.y), name: brittle ? 'UTS' : symHtml('Rp0.2 / UTS'), mode: 'markers',
    marker: dot(c), hoverinfo: 'none', showlegend: false });

  // Inset: elastic region, strain <= 3 x Rp strain (1 % when brittle).
  const zoomMax = yld ? 3 * yld.strain * 100 : 1;
  const zx: number[] = [], zy: number[] = [];
  xs.forEach((x, i) => { if (x <= zoomMax) { zx.push(x); zy.push(ys[i]); } });
  const zTop = yld ? 1.2 * yld.stress : Math.max(...zy, 1) * 1.1;
  const inset = (trace: Record<string, any>) => ({ ...trace, xaxis: 'x2', yaxis: 'y2', showlegend: false, hoverinfo: 'skip' });
  data.push(
    inset(lines(zx, zy, '', c.s1, 2.5, undefined)),
    inset(lines(eLine, eLineY, '', c.s3, 1.2, 'dash')),
  );
  if (off) data.push(inset(lines(off[0], off[1], '', c.s2, 1.2, 'dot')));
  if (yld) data.push(inset({ x: [yld.strain * 100], y: [yld.stress], mode: 'markers', marker: dot(c, 8) }));

  const layout = baseLayout(c);
  layout.xaxis = axis(c, t('Mühendislik gerinimi, %'), false, { range: [0, Math.max(...[xs, ...others.map((o) => o.x)].map((x) => Math.max(...x)), 0.1) * 1.03] });
  layout.yaxis = axis(c, t('Mühendislik gerilmesi, MPa'), true, { range: [0, Math.max(uts.stress, ...others.map((o) => Math.max(...o.y))) * 1.15] });
  const ia = (o: Record<string, any>) => ({ showgrid: false, zeroline: false, showline: true, linecolor: c.axis, mirror: true,
    tickfont: { family: MONO, size: 10, color: c.muted }, ticks: '', fixedrange: true, ...o });
  layout.xaxis2 = ia({ domain: INSET.x, anchor: 'y2', range: [0, zoomMax] });
  layout.yaxis2 = ia({ domain: INSET.y, anchor: 'x2', range: [0, zTop] });
  layout.shapes = [
    ...(result.stats ? [] : [band(c, range, false)]), // before the inset background, so the inset box covers it
    { type: 'rect', xref: 'paper', yref: 'paper', x0: 0.535, x1: 0.985, y0: 0.04, y1: 0.54,
      fillcolor: c.card, line: { color: c.axis, width: 1 }, layer: 'below' },
    ...(result.stats ? [] : [band(c, range, true)]),
  ];
  const label = (ad: string, v: number) => `${result.stats ? t('Ort. {ad}', { ad }) : ad} ${mpa(v)} MPa`;
  const st: number | null = ch.eng.stitch_strain ?? null;
  if (st !== null) {
    layout.shapes.push({ type: 'line', xref: 'x', yref: 'paper', x0: st * 100, x1: st * 100, y0: 0, y1: 1,
      line: { color: c.muted, width: 1, dash: 'dash' } });
  }
  layout.annotations = [
    ...(st !== null ? [{ x: st * 100, y: 1, xref: 'x', yref: 'paper', yanchor: 'bottom', showarrow: false,
      text: t('gerinim verisinin tahminî geçişi → travers yer değiştirmesi'), font: { family: SANS, size: 11, color: c.muted } }] : []),
    ...(yld ? [leader(c, yld.strain * 100, yld.stress, symHtml(label(t('Rp0,2'), yld.stress)), 70, 40)] : []),
    leader(c, uts.strain * 100, uts.stress, label('UTS', uts.stress), 0, -36),
    { xref: 'paper', yref: 'paper', x: 0.545, y: 0.525, xanchor: 'left', yanchor: 'top', showarrow: false,
      text: t('Yakın görünüm · elastik bölge'), font: { family: SANS, size: 11, color: c.muted } },
  ];
  return { data, layout };
}
