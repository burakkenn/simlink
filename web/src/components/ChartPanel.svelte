<script lang="ts">
  import { onMount } from 'svelte';
  import Plotly from 'plotly.js-basic-dist-min';
  import type { CaseRow } from '../lib/api';
  import { app } from '../lib/store.svelte';
  import { chartColors, baseLayout, axis, MONO } from '../charts/theme';
  import { heywood, solved } from '../lib/view';
  import { fmt } from '../lib/format';

  let { rows }: { rows: CaseRow[] } = $props();
  let plot: HTMLDivElement;
  let themeTick = $state(0);
  const CONFIG = { displayModeBar: false, responsive: true, displaylogo: false };

  const ok = $derived(solved(rows));
  const plate = $derived(app.templateKey === 'plate');
  const cmp = $derived(!plate && ok[0] && ok[0].outputs.max_diff_pct != null ? ok[0].outputs : null);

  onMount(() => {
    const mo = new MutationObserver(() => themeTick++);
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    return () => { mo.disconnect(); Plotly.purge(plot); };
  });

  $effect(() => {
    void themeTick;
    const c = chartColors();
    const ref = { color: c.muted, dash: 'dash', width: 1.6 };
    let data: any[] = [];
    let xt = '', yt = '';
    if (plate) {
      const pts = ok.map((r) => [r.params.d / r.params.W, r.outputs.kt_net] as [number, number]).sort((a, b) => a[0] - b[0]);
      const dw = Array.from({ length: 100 }, (_, i) => 0.02 + (0.88 * i) / 99);
      data = [
        { x: dw, y: dw.map(heywood), mode: 'lines', name: 'Heywood (el hesabı)', line: ref, hoverinfo: 'skip' },
        { x: pts.map((p) => p[0]), y: pts.map((p) => p[1]), mode: 'markers+lines', name: 'ANSYS (SimLink)',
          line: { color: c.s1, width: 2.2 }, marker: { size: 8, color: c.s1, line: { width: 2, color: c.card } },
          hovertemplate: 'd/W %{x:.3f}<br>Kt %{y:.3f}<extra></extra>' },
      ];
      xt = 'd/W'; yt = 'Kt_net';
    } else if (ok[0]) {
      const e = ok[0].outputs.eng_curve as [number, number][];
      const tc = app.material?.test_curve;
      if (tc) data.push({ x: tc.map((p) => p[0]), y: tc.map((p) => p[1]), mode: 'lines', name: 'Test', line: ref, hoverinfo: 'skip' });
      data.push({ x: e.map((p) => p[0]), y: e.map((p) => p[1]), mode: 'lines', name: 'ANSYS (SimLink)',
        line: { color: c.s1, width: 2.2 }, hovertemplate: 'ε %{x:.4f}<br>σ %{y:.1f} MPa<extra></extra>' });
      xt = 'Mühendislik gerinimi [-]'; yt = 'Mühendislik gerilmesi [MPa]';
    }
    const layout = { ...baseLayout(c), height: 400, xaxis: axis(c, xt, false), yaxis: axis(c, yt, true),
      hoverlabel: { font: { family: MONO } } };
    void Plotly.react(plot, data, layout, CONFIG);
  });
</script>

<section class="card">
  <h2>{plate ? 'Kt_net – d/W' : 'Gerilme–gerinim (mühendislik)'}</h2>
  <div class="plot" bind:this={plot}></div>
  {#if cmp}
    <p class="cmp">Test eğrisinden en büyük fark (UTS'ye kadar): <b class="mono">%{fmt(cmp.max_diff_pct)}</b>,
      UTS farkı: <b class="mono">%{fmt(cmp.uts_diff_pct)}</b></p>
  {/if}
</section>

<style>
  h2 { margin: 0; padding: 16px 18px 0; font-size: 15px; }
  .plot { padding: 0 8px; min-height: 400px; }
  .cmp { margin: 0; padding: 0 18px 16px; font-size: 13px; color: var(--muted); }
  .cmp b { color: var(--ink); }
</style>
