<script lang="ts">
  import { onMount } from 'svelte';
  import Plotly from 'plotly.js-basic-dist-min';
  import type { CaseRow } from '../lib/api';
  import { app } from '../lib/store.svelte';
  import { chartColors, baseLayout, axis, MONO } from '../charts/theme';
  import { caseLabel, meshRange } from '../lib/view';
  import { fmt } from '../lib/format';

  let { rows }: { rows: CaseRow[] } = $props();
  let plot: HTMLDivElement;
  let themeTick = $state(0);
  let chosen = $state<number | null>(null);
  const CONFIG = { displayModeBar: false, responsive: true, displaylogo: false };

  const has = (r: CaseRow) => (r.mesh?.length ?? 0) > 0;
  const idx = $derived(chosen !== null && rows[chosen] && has(rows[chosen]) ? chosen : rows.findIndex(has));
  const row = $derived(idx >= 0 ? rows[idx] : null);
  const mesh = $derived(row?.mesh ?? []);
  const main = $derived(app.template?.main_output ?? '');
  const kN = $derived(main === 'F_max');
  const show = (v: number | null) => (v == null ? null : kN ? v / 1000 : v);
  const unit = $derived(kN ? `${main} (kN)` : main);
  const change = (i: number) => {
    const a = mesh[i - 1]?.value, b = mesh[i]?.value;
    return i > 0 && a && b != null ? (Math.abs(b - a) / Math.abs(a)) * 100 : null;
  };
  const last = $derived(mesh.length - 1);
  const pick = $derived(row?.mesh_level ?? last);
  const flags = $derived(row?.flags ?? []);

  $effect(() => {
    void app.job?.folder;
    chosen = null; // new run: start again from its first case
  });

  onMount(() => {
    const mo = new MutationObserver(() => themeTick++);
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    return () => { mo.disconnect(); Plotly.purge(plot); };
  });

  $effect(() => {
    void themeTick;
    const c = chartColors();
    const x = mesh.map((m) => m.n_elem), y = mesh.map((m) => show(m.value));
    const sel = mesh.findIndex((m) => m.level === pick);
    const data: any[] = [
      { x, y, mode: 'lines+markers', name: 'ağ adımları', showlegend: false, line: { color: c.s1, width: 2.2 },
        marker: { size: 10, color: c.s1, line: { width: 2, color: c.card } },
        text: mesh.map((m) => `${m.level + 1}. ağ`), hovertemplate: '%{text}<br>%{x} eleman<br>%{y:.4g}<extra></extra>' },
    ];
    if (sel >= 0) data.push({ x: [x[sel]], y: [y[sel]], mode: 'markers+text', showlegend: false, hoverinfo: 'skip',
      marker: { size: 16, color: c.card, line: { width: 3, color: c.s1 } },
      text: [`${pick + 1}. ağ ✓ seçilen`], textposition: 'top left', textfont: { color: c.s1, size: 12 } });
    const layout = { ...baseLayout(c), height: 300, showlegend: false,
      xaxis: axis(c, 'eleman sayısı (log)', false, { type: 'log' }),
      yaxis: axis(c, unit, true, sel >= 0 && y[sel] != null ? { range: meshRange(y.filter((v): v is number => v != null), y[sel] as number) } : {}),
      hoverlabel: { font: { family: MONO } } };
    if (plot) void Plotly.react(plot, data, layout, CONFIG);
  });
</script>

<section class="card pad">
  <div class="head">
    <h2>Ağ yakınsaması</h2>
    {#if rows.length > 1}
      <select aria-label="Durum (ağ)" value={idx} onchange={(e) => (chosen = Number(e.currentTarget.value))}>
        {#each rows as r, i (i)}<option value={i} disabled={!has(r)}>{caseLabel(rows, i)}</option>{/each}
      </select>
    {/if}
  </div>
  <p class="hint">SimLink ağı adım adım sıklaştırdı; sonuç artık değişmeyince durdu. Yatay eksen: eleman sayısı, dikey: {main}.</p>
  <div class="plot" bind:this={plot}></div>
  <table>
    <thead><tr><th>ağ</th><th class="num">eleman sayısı</th><th class="num">{unit}</th><th class="num">bir öncekine göre değişim</th></tr></thead>
    <tbody>
      {#each mesh as m, i (m.level)}
        <tr class:sel={m.level === pick}>
          <td>{m.level + 1}. ağ{m.level === pick ? ' ✓' : ''}</td>
          <td class="num mono">{m.n_elem ?? '—'}</td>
          <td class="num mono">{fmt(show(m.value))}</td>
          <td class="num mono">{change(i) == null ? '—' : `%${fmt(change(i))}`}</td>
        </tr>
      {/each}
    </tbody>
  </table>
  {#if row}
    {#if flags.includes('ağ yakınsamadı')}
      <p class="msg warn">{pick + 2}. ağ çözülemedi; sonuçlar ve resimler {pick + 1}. ağdan.{#if flags.includes('ağ yetersiz') && change(last) != null} Son fark %{fmt(change(last))}, sınırın (%2) üstünde: sonuç ağa bağlı olabilir.{/if}</p>
    {:else if flags.includes('ağ yetersiz')}
      <p class="msg warn">{pick + 1} ağda da sonuç %2'den fazla değişti; sonuç ağa bağlı olabilir. Sonuçlar en sık ağdan.</p>
    {:else if mesh.length > 1 && change(last) != null}
      <p class="msg ok">✔ Ağ {pick + 1}. adımda oturdu: son iki ağ arasındaki fark %{fmt(change(last))} (sınır %2). Grafik, tablo ve resimler bu ağdan.</p>
    {/if}
  {/if}
</section>

<style>
  .pad { padding: 16px 18px; display: flex; flex-direction: column; gap: 10px; }
  .head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
  h2 { margin: 0; font-size: 15px; }
  .hint { margin: 0; font-size: 12px; color: var(--muted); }
  .plot { min-height: 300px; }
  table { border-collapse: collapse; font-size: 13px; width: 100%; }
  th { font-size: 11px; font-weight: 600; color: var(--muted); text-align: left; padding: 6px 10px; border-bottom: 1px solid var(--line); }
  td { padding: 7px 10px; border-bottom: 1px solid var(--line); }
  .num { text-align: right; }
  tr.sel td { font-weight: 700; color: var(--accent-ink); }
  .msg { margin: 0; font-size: 13px; }
  .ok { color: var(--ink); }
  .warn { color: var(--warn); }
</style>
