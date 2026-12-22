<script lang="ts">
  import { onMount } from 'svelte';
  import Plotly from 'plotly.js-basic-dist-min';
  import { symHtml } from '../../lib/sym';
  import { lang, t } from '../../lib/i18n.svelte';
  import { material as app } from '../lib/store.svelte';
  import { axis, baseLayout, chartColors, measured } from '../charts/theme';
  import { trueAxes } from '../charts/true';

  /** The loaded hardening table as it is: true stress over plastic strain. */
  let plot: HTMLDivElement;
  let themeTick = $state(0);

  $effect(() => {
    void themeTick;
    void lang();
    const rows = app.table?.rows ?? [];
    const c = chartColors();
    const layout = baseLayout(c);
    layout.showlegend = false;
    layout.xaxis = axis(c);
    layout.yaxis = axis(c);
    layout.annotations = trueAxes(c);
    void Plotly.react(plot, [{ x: rows.map((r) => r[0]), y: rows.map((r) => r[1]), mode: 'lines+markers',
      line: measured(c), marker: { color: c.ink, size: 9 } }], layout,
    { displayModeBar: false, responsive: true, displaylogo: false });
  });

  onMount(() => {
    const theme = new MutationObserver(() => themeTick++);
    theme.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    // drawn while the step is hidden (a reload on Simülasyon), it takes its width when shown
    const size = new ResizeObserver(() => { if (plot.clientWidth) void Plotly.Plots.resize(plot); });
    size.observe(plot);
    return () => { theme.disconnect(); size.disconnect(); Plotly.purge(plot); };
  });
</script>

<div class="chart">
  <div class="plot-box"><div class="plot" bind:this={plot}></div></div>
  <h2>{@html symHtml(t('Pekleşme tablosu (σ–εp)'))}</h2>
</div>

<style>
  .chart { display: flex; flex-direction: column; height: 100%; min-height: 0; }
  .plot-box { position: relative; flex: 1; min-height: 0; }
  .plot { position: absolute; inset: 0; }
  h2 { margin: 0; padding-left: 46px; line-height: 44px; font-size: 16px; font-weight: 600; }
</style>
