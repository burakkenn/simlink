import { symHtml } from '../../lib/sym';
import type { AnalyzeResult } from '../lib/api';
import { num } from '../lib/format';
import { t } from '../../lib/i18n.svelte';
import { axis, baseLayout, dot, SANS, type ChartColors } from './theme';
import type { Figure } from './eng';

/** Measured curve plus Swift / Voce extension past UTS. Returns null when there is no extension. */
export function extFigure(result: AnalyzeResult, c: ChartColors): Figure | null {
  const x = result.charts.ext;
  if (!x) return null;
  const m = result.charts.true;
  const data: Record<string, any>[] = [
    { x: m.eps_p, y: m.sigma_p, name: result.stats ? t('Ortalama') : t('Deneyden türetilen'), mode: 'lines', line: { color: c.s1, width: 2.5 }, hoverinfo: 'none' },
    { x: x.x, y: x.swift, name: 'Swift', mode: 'lines', line: { color: c.s2, width: 1.2 }, opacity: 0.45, hoverinfo: 'none' },
    { x: x.x, y: x.voce, name: 'Voce', mode: 'lines', line: { color: c.s3, width: 1.2 }, opacity: 0.45, hoverinfo: 'none' },
    { x: x.x, y: x.used, name: t('Kullanılan (α = {a})', { a: num(x.alpha, 2) }), mode: 'lines',
      line: { color: c.s1, width: 2.5, dash: 'dash' }, hoverinfo: 'none' },
  ];
  if (x.fracture) {
    data.push({ x: [x.fracture[0]], y: [x.fracture[1]], name: t("Kopma (Z'den tahmin)"), mode: 'markers', marker: dot(c), hoverinfo: 'none' });
  }
  const layout = baseLayout(c);
  layout.xaxis = axis(c, symHtml(t('Gerçek plastik gerinim, εp (–)')), false);
  layout.yaxis = axis(c, t('Gerçek gerilme, MPa'), true);
  layout.shapes = [{ type: 'line', x0: x.eps_end, x1: x.eps_end, yref: 'paper', y0: 0, y1: 1,
    line: { color: c.axis, width: 1, dash: 'dot' } }];
  layout.annotations = [{ x: x.eps_end, yref: 'paper', y: 1, text: result.stats ? t('Ortak ölçüm aralığının sonu → tahmin') : t('UTS → tahmin'), showarrow: false,
    xanchor: 'left', yanchor: 'top', xshift: 6, font: { family: SANS, size: 11, color: c.muted } }];
  return { data, layout };
}
