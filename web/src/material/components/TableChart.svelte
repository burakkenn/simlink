<script lang="ts">
  import { onMount } from 'svelte';
  import Plotly from 'plotly.js-basic-dist-min';
  import { symHtml } from '../../lib/sym';
  import { lang, t } from '../../lib/i18n.svelte';
  import { material as app } from '../lib/store.svelte';
  import { axis, baseLayout, chartColors } from '../charts/theme';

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
    layout.margin.t = 8;
    layout.xaxis = axis(c, symHtml(t('Gerçek plastik gerinim, εp (–)')), false);
    layout.yaxis = axis(c, t('Gerçek gerilme, MPa'), true);
    void Plotly.react(plot, [{ x: rows.map((r) => r[0]), y: rows.map((r) => r[1]), mode: 'lines+markers',
      line: { color: c.s1, width: 2.5 }, marker: { color: c.s1, size: 5 } }], layout,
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

<div class="panel">
  <h2>{@html symHtml(t('Pekleşme tablosu (σ–εp)'))}</h2>
  <div class="plot" bind:this={plot}></div>
</div>

<style>
  .panel { padding: 16px 18px 12px; }
  h2 { margin: 0 0 6px; text-align: right; font-size: 13px; }
  .plot { height: 430px; }
</style>
