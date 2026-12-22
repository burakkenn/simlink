import { lang, t } from '../../lib/i18n.svelte';

export interface ChartColors {
  s1: string; s2: string; s3: string;
  ink: string; muted: string; grid: string; axis: string; card: string; bg: string;
}

/** Reads the chart colours from the CSS variables of the current theme. */
export function chartColors(): ChartColors {
  const cs = getComputedStyle(document.documentElement);
  const v = (n: string) => cs.getPropertyValue(n).trim();
  return {
    s1: v('--series-1'), s2: v('--series-2'), s3: v('--series-3'),
    ink: v('--ink'), muted: v('--muted'), grid: v('--grid'), axis: v('--axis'), card: v('--card'), bg: v('--bg'),
  };
}

/** '#rrggbb' -> 'rgba(r,g,b,a)'; other colour strings are returned unchanged. */
export function withAlpha(hex: string, a: number): string {
  const m = /^#([0-9a-f]{6})$/i.exec(hex.trim());
  if (!m) return hex;
  const n = parseInt(m[1], 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
}

export const SANS = 'Manrope Variable, Manrope, system-ui, sans-serif';

/** Shared layout pieces: the curve stands on the ground of the app, with two axis lines and nothing behind it. */
export function baseLayout(c: ChartColors): Record<string, any> {
  return {
    paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)',
    font: { family: SANS, color: c.ink },
    separators: lang() === 'en' ? '.,' : ',.', // decimal mark of the axis numbers
    margin: { l: 56, r: 14, t: 22, b: 60 },
    hovermode: 'closest', dragmode: 'zoom',
    hoverdistance: 8, spikedistance: 8,
    // bottom right: the room under a stress curve
    legend: { x: 1, xanchor: 'right', y: 0.03, yanchor: 'bottom', font: { size: 13, color: c.muted }, bgcolor: 'rgba(0,0,0,0)' },
    showlegend: true,
  };
}

export function axis(c: ChartColors, extra: Record<string, any> = {}): Record<string, any> {
  return {
    tickfont: { family: SANS, size: 13, color: c.muted }, nticks: 7,
    showgrid: false, zeroline: false, showline: true, linecolor: c.muted, linewidth: 1.2,
    ticks: 'outside', ticklen: 14, tickcolor: 'rgba(0,0,0,0)', // room between the axis and its numbers: a handle of the E range stands on the axis
    showspikes: true, spikemode: 'across', spikesnap: 'data', spikethickness: 1, spikedash: 'solid', spikecolor: c.muted,
    ...extra,
  };
}

/** What the axes are, written at their ends: the stress beside the top, the strain under the right end. */
export function axisNames(c: ChartColors, x: string, y: string): Record<string, any>[] {
  const base = { xref: 'paper', yref: 'paper', showarrow: false, font: { family: SANS, size: 14, color: c.muted } };
  return [{ ...base, text: y, x: 0, xanchor: 'left', xshift: 8, y: 1, yanchor: 'bottom', yshift: -2 },
    { ...base, text: x, x: 1, xanchor: 'right', y: 0, yanchor: 'top', yshift: -34 }];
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

/** Round marker with a ring in the colour of the ground. */
export function dot(c: ChartColors, size = 14): Record<string, any> {
  return { size, symbol: 'circle', color: c.ink, line: { width: 2, color: c.bg } };
}

/** The measured curve: thick, in the colour of the text. */
export const measured = (c: ChartColors): Record<string, any> => ({ color: c.ink, width: 4 });
