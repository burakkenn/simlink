import { lang, t } from '../../lib/i18n.svelte';

export interface ChartColors {
  s1: string; s2: string; s3: string;
  ink: string; muted: string; grid: string; axis: string; card: string;
}

/** Reads the chart colours from the CSS variables of the current theme. */
export function chartColors(): ChartColors {
  const cs = getComputedStyle(document.documentElement);
  const v = (n: string) => cs.getPropertyValue(n).trim();
  return {
    s1: v('--series-1'), s2: v('--series-2'), s3: v('--series-3'),
    ink: v('--ink'), muted: v('--muted'), grid: v('--grid'), axis: v('--axis'), card: v('--card'),
  };
}

/** '#rrggbb' -> 'rgba(r,g,b,a)'; other colour strings are returned unchanged. */
export function withAlpha(hex: string, a: number): string {
  const m = /^#([0-9a-f]{6})$/i.exec(hex.trim());
  if (!m) return hex;
  const n = parseInt(m[1], 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
}

export const MONO = 'JetBrains Mono, ui-monospace, monospace';
export const SANS = 'Manrope Variable, Manrope, system-ui, sans-serif';

/** Shared layout pieces for style "D": only horizontal grid, no frame. */
export function baseLayout(c: ChartColors): Record<string, any> {
  return {
    paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)',
    font: { family: SANS, color: c.ink },
    separators: lang() === 'en' ? '.,' : ',.', // decimal mark of the axis numbers
    margin: { l: 64, r: 16, t: 36, b: 52 },
    hovermode: 'closest', dragmode: 'zoom',
    hoverdistance: 8, spikedistance: 8,
    legend: { orientation: 'h', x: 0, y: 1.02, yanchor: 'bottom', font: { size: 12, color: c.muted }, bgcolor: 'rgba(0,0,0,0)' },
    showlegend: true,
  };
}

export function axis(c: ChartColors, title: string, horizontalGrid: boolean, extra: Record<string, any> = {}): Record<string, any> {
  return {
    title: { text: title, font: { family: SANS, size: 12, color: c.muted }, standoff: 10 },
    tickfont: { family: MONO, size: 11, color: c.muted },
    showgrid: horizontalGrid, gridcolor: c.grid, gridwidth: 1,
    zeroline: false, showline: !horizontalGrid, linecolor: c.axis, linewidth: 1,
    ticks: '', automargin: true,
    showspikes: true, spikemode: 'across', spikesnap: 'data', spikethickness: 1, spikedash: 'solid', spikecolor: c.muted,
    ...extra,
  };
}

/** ±1 sd band around a mean curve (two traces: lower edge, then upper edge filled down to it). */
export function sdBand(c: ChartColors, x: number[], y: number[], sd: number[] | null | undefined): Record<string, any>[] {
  if (!sd) return [];
  const edge = (k: number) => y.map((v, i) => v + k * (sd[i] ?? 0));
  const base = { x, mode: 'lines', line: { width: 0, color: c.s1 }, hoverinfo: 'skip', legendgroup: 'sd' };
  return [
    { ...base, y: edge(-1), name: '', showlegend: false },
    { ...base, y: edge(1), name: t('±1 std. sapma'), fill: 'tonexty', fillcolor: withAlpha(c.s1, 0.16) },
  ];
}

/** Round marker with a card-coloured ring (style D). */
export function dot(c: ChartColors, size = 10): Record<string, any> {
  return { size, symbol: 'circle', color: c.ink, line: { width: 2, color: c.card } };
}

/** Boxed mono label with a leader line to the point. */
export function leader(c: ChartColors, x: number, y: number, text: string, ax: number, ay: number): Record<string, any> {
  return {
    x, y, xref: 'x', yref: 'y', text, showarrow: true, arrowhead: 0, arrowwidth: 1.2, arrowcolor: c.muted,
    ax, ay, standoff: 6, bgcolor: c.card, bordercolor: c.axis, borderwidth: 1, borderpad: 4,
    font: { family: MONO, size: 12, color: c.ink },
  };
}
