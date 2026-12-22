import { symHtml } from '../../lib/sym';
import type { AnalyzeResult } from '../lib/api';
import { t } from '../../lib/i18n.svelte';
import { axis, axisNames, baseLayout, measured, sdBand, type ChartColors } from './theme';
import type { Figure } from './eng';

export const trueAxes = (c: ChartColors) => axisNames(c, symHtml(t('Gerçek plastik gerinim, εp (–)')), t('Gerçek gerilme, MPa'));

/** True plastic stress-strain with the fitted hardening models. */
export function trueFigure(result: AnalyzeResult, c: ChartColors): Figure {
  const d = result.charts.true;
  const data: Record<string, any>[] = [
    ...sdBand(c, d.eps_p, d.sigma_p, d.sd),
    { x: d.eps_p, y: d.sigma_p, name: result.stats ? t('Ortalama') : t('Deneyden türetilen'), mode: 'lines', line: measured(c), hoverinfo: 'none' },
  ];
  const modelName = (m: string) => {
    const name = m.charAt(0).toUpperCase() + m.slice(1);
    return result.stats ? t('{model} (ortalama eğriye)', { model: name }) : name;
  };
  const styles = [[c.s2, 'dash'], [c.s3, 'dot']];
  (result.charts.models ?? []).forEach((m: any, i: number) => {
    const [color, dash] = styles[i % styles.length];
    data.push({ x: m.x, y: m.y, name: modelName(m.model), mode: 'lines', line: { color, width: 2, dash }, hoverinfo: 'none' });
  });
  const layout = baseLayout(c);
  layout.xaxis = axis(c);
  layout.yaxis = axis(c);
  layout.annotations = trueAxes(c);
  return { data, layout };
}
