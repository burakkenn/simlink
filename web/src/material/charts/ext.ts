import type { AnalyzeResult } from '../lib/api';
import { num } from '../lib/format';
import { t } from '../../lib/i18n.svelte';
import { axis, baseLayout, dot, measured, SANS, type ChartColors } from './theme';
import type { Figure } from './eng';
import { trueAxes } from './true';

/** Measured curve plus Swift / Voce extension past UTS. Returns null when there is no extension. */
export function extFigure(result: AnalyzeResult, c: ChartColors): Figure | null {
  const x = result.charts.ext;
  if (!x) return null;
  const m = result.charts.true;
  const data: Record<string, any>[] = [
    { x: m.eps_p, y: m.sigma_p, name: result.stats ? t('Ortalama') : t('Deneyden türetilen'), mode: 'lines', line: measured(c), hoverinfo: 'none' },
    { x: x.x, y: x.swift, name: 'Swift', mode: 'lines', line: { color: c.s2, width: 1.4 }, hoverinfo: 'none' },
    { x: x.x, y: x.voce, name: 'Voce', mode: 'lines', line: { color: c.s3, width: 1.4 }, hoverinfo: 'none' },
    { x: x.x, y: x.used, name: t('Kullanılan (α = {a})', { a: num(x.alpha, 2) }), mode: 'lines',
      line: { ...measured(c), width: 3, dash: 'dash' }, hoverinfo: 'none' },
  ];
  if (x.fracture) {
    data.push({ x: [x.fracture[0]], y: [x.fracture[1]], name: t("Kopma (Z'den tahmin)"), mode: 'markers', marker: dot(c), hoverinfo: 'none' });
  }
  const layout = baseLayout(c);
  layout.xaxis = axis(c);
  layout.yaxis = axis(c);
  layout.shapes = [{ type: 'line', x0: x.eps_end, x1: x.eps_end, yref: 'paper', y0: 0, y1: 1,
    line: { color: c.muted, width: 1, dash: 'dot' } }];
  layout.annotations = [...trueAxes(c), { x: x.eps_end, yref: 'paper', y: 0.94, text: result.stats ? t('Ortak ölçüm aralığının sonu → tahmin') : t('UTS → tahmin'), showarrow: false,
    xanchor: 'left', yanchor: 'top', xshift: 6, font: { family: SANS, size: 13, color: c.muted } }];
  return { data, layout };
}
