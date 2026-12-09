<script lang="ts">
  import { onMount } from 'svelte';
  import Plotly from 'plotly.js-basic-dist-min';
  import type { CaseRow } from '../lib/api';
  import { app } from '../lib/store.svelte';
  import { chartColors, baseLayout, axis, MONO } from '../charts/theme';
  import { heywood, isTensile, solved } from '../lib/view';
  import { fmt } from '../lib/format';

  let { rows }: { rows: CaseRow[] } = $props();
  let plot: HTMLDivElement;
  let themeTick = $state(0);
  const CONFIG = { displayModeBar: false, responsive: true, displaylogo: false };

  const ok = $derived(solved(rows));
  const plate = $derived(app.templateKey === 'plate');
  const notched = $derived(app.templateKey === 'notched');
  const cmp = $derived(isTensile(app.templateKey) && ok[0] && ok[0].outputs.max_diff_pct != null ? ok[0].outputs : null);
  const peak = $derived(notched && ok[0] && ok[0].outputs.peak_diff_pct != null ? ok[0].outputs : null);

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
    } else if (notched && ok[0]) {
      const tests = app.job?.test_curves ?? [];
      const colors = [c.s2, c.s3];
      tests.forEach((t, i) => data.push({ x: t.points.map((p) => p[0]), y: t.points.map((p) => p[1] / 1000), mode: 'lines',
        name: t.name.replace(/\.[^.]+$/, ''), line: { color: colors[i] ?? c.muted, dash: 'dash', width: 1.8 },
        hovertemplate: 'ΔL %{x:.3f} mm<br>F %{y:.2f} kN<extra></extra>' }));
      const e = ok[0].outputs.curve as [number, number][];
      data.push({ x: e.map((p) => p[0]), y: e.map((p) => p[1] / 1000), mode: 'lines', name: 'ANSYS (SimLink)',
        line: { color: c.s1, width: 3 }, hovertemplate: 'ΔL %{x:.3f} mm<br>F %{y:.2f} kN<extra></extra>' });
      xt = 'Uzama (ölçüm boyu) [mm]'; yt = 'Kuvvet [kN]';
    } else if (ok[0]) {
      const e = ok[0].outputs.eng_curve as [number, number][];
      const tc = app.job?.test_curve;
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
  <h2>{plate ? 'Kt_net – d/W' : notched ? 'Kuvvet–uzama' : 'Gerilme–gerinim (mühendislik)'}</h2>
  <div class="plot" bind:this={plot}></div>
  {#if peak}
    <p class="cmp">ANSYS tepe kuvveti <b class="mono">{fmt(peak.F_max / 1000)}</b> kN, test ortalamasından
      <b class="mono">%{fmt(peak.peak_diff_pct)}</b> farklı (testler: <span class="mono">{fmt(peak.test_peak_min / 1000)}–{fmt(peak.test_peak_max / 1000)}</span> kN)</p>
  {/if}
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
