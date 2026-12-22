<script lang="ts">
  import { symHtml, symInHtml } from '../lib/sym';
  import { onMount } from 'svelte';
  import Plotly from 'plotly.js-basic-dist-min';
  import type { CaseRow } from '../lib/api';
  import { app } from '../lib/store.svelte';
  import { t, tr } from '../lib/i18n.svelte';
  import { chartColors, baseLayout, axis, MONO } from '../charts/theme';
  import { meshRange, meshSummary, LOCAL_LABELS, refineNote, timeRange, unmeasured } from '../lib/view';
  import { fmt } from '../lib/format';
  import CasePicker from './CasePicker.svelte';
  import Icon from './Icon.svelte';

  let { rows }: { rows: CaseRow[] } = $props();
  let plot: HTMLDivElement | undefined = $state();
  let themeTick = $state(0);
  const CONFIG = { displayModeBar: false, responsive: true, displaylogo: false };

  /** the case of the whole result */
  const row = $derived(app.look.row);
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
  const locals = $derived(app.template?.local_outputs ?? []);
  const localChange = (i: number, k: string) => {
    const a = mesh[i - 1]?.local?.[k], b = mesh[i]?.local?.[k];
    return i > 0 && a && b != null && !mesh[i - 1]?.failed ? (Math.abs(b - a) / Math.abs(a)) * 100 : null;
  };
  const note = $derived(row && locals.length ? refineNote(row) : '');
  const unknown = $derived(row && locals.length ? unmeasured(row, locals.map(([k]) => k)) : []);
  const unknownText = $derived(unknown.map((k) => (k === null ? main : t(LOCAL_LABELS[k] ?? k))).join(', '));
  const settledAll = $derived(!!row && locals.length > 0 && unknown.length === 0 && (row.unsettled ?? []).length === 0 && !flags.includes('ağ yakınsamadı'));
  const nRefine = $derived(rows.filter((r) => r.can_refine).length);
  const busy = $derived(app.busy);
  const richText = $derived.by(() => {
    const r = row?.richardson ?? {};
    const parts: string[] = [];
    if (main in r) parts.push(`${main} ${r[main] == null ? '—' : fmt(show(r[main] as number))}${kN ? ' kN' : ''}`);
    for (const [k, label, u] of locals) if (k in r) parts.push(`${tr(label)} ${r[k] == null ? '—' : fmt(r[k])}${u ? ' ' + u : ''}`);
    return parts.join(' · ');
  });

  onMount(() => {
    const mo = new MutationObserver(() => themeTick++);
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    return () => { mo.disconnect(); if (plot) Plotly.purge(plot); };
  });

  $effect(() => {
    void themeTick;
    const c = chartColors();
    const x = mesh.map((m) => m.n_elem), y = mesh.map((m) => show(m.value));
    const sel = mesh.findIndex((m) => m.level === pick);
    const data: any[] = [
      { x, y, mode: 'lines+markers', name: t('ağ adımları'), showlegend: false, line: { color: c.s1, width: 2.2 },
        marker: { size: 10, color: c.s1, line: { width: 2, color: c.card } },
        text: mesh.map((m) => t('{n}. ağ', { n: m.level + 1 })), hovertemplate: '%{text}<br>' + t('{n} eleman', { n: '%{x}' }) + '<br>%{y:.4g}<extra></extra>' },
    ];
    if (sel >= 0) data.push({ x: [x[sel]], y: [y[sel]], mode: 'markers+text', showlegend: false, hoverinfo: 'skip',
      marker: { size: 16, color: c.card, line: { width: 3, color: c.s1 } },
      text: [t('{n}. ağ ✓ seçilen', { n: pick + 1 })], textposition: 'top left', textfont: { color: c.s1, size: 12 } });
    const layout = { ...baseLayout(c), height: 230, showlegend: false,
      xaxis: axis(c, t('eleman sayısı (log)'), false, { type: 'log' }),
      yaxis: axis(c, symHtml(unit), true, sel >= 0 && y[sel] != null ? { range: meshRange(y.filter((v): v is number => v != null), y[sel] as number) } : {}),
      hoverlabel: { font: { family: MONO } } };
    if (plot) void Plotly.react(plot, data, layout, CONFIG);
  });
</script>

<section class="pad" aria-label={t('Ağ yakınsaması')}>
  <CasePicker />
  {#if row && meshSummary([row], main)}<p class="lead">{@html symHtml(meshSummary([row], main))}</p>{/if}
  {#if rows.length > 1 && meshSummary(rows, main)}<p class="hint">{@html symHtml(meshSummary(rows, main))}</p>{/if}
  {#if mesh.length}
  <div class="plot" bind:this={plot}></div>
  <div class="scroll"><table>
    <thead><tr><th>{t('ağ')}</th><th class="num">{t('eleman sayısı')}</th><th class="num">{@html symHtml(unit)}</th><th class="num">{t('bir öncekine göre değişim')}</th>{#each locals as [, label, u] (label)}<th class="num">{tr(label)}{u ? ` (${u})` : ''}</th><th class="num">{t('değişim')}</th>{/each}</tr></thead>
    <tbody>
      {#each mesh as m, i (m.level)}
        <tr class:sel={m.level === pick}>
          <td>{t('{n}. ağ', { n: m.level + 1 })}{m.level === pick ? ' ✓' : ''}{m.failed ? ' ' + t('— çözülemedi') : ''}</td>
          <td class="num mono">{m.n_elem ?? '—'}</td>
          <td class="num mono">{m.failed ? '—' : fmt(show(m.value))}</td>
          <td class="num mono">{change(i) == null || m.failed ? '—' : t('%{v}', { v: fmt(change(i)) })}</td>
          {#each locals as [k] (k)}
            <td class="num mono">{m.local?.[k] == null ? '—' : fmt(m.local[k])}</td>
            <td class="num mono" class:moving={(localChange(i, k) ?? 0) > 2}>{localChange(i, k) == null ? '—' : t('%{v}', { v: fmt(localChange(i, k)) })}</td>
          {/each}
        </tr>
      {/each}
    </tbody>
  </table></div>
  {#if row}
    {#if flags.includes('ağ yakınsamadı')}
      <p class="msg warn">{t('{m}. ağ çözülemedi; sonuçlar ve görüntüler {n}. ağdan.', { m: pick + 2, n: pick + 1 })}{#if flags.includes('ağ yetersiz') && change(last) != null}{' '}{t('Son fark %{v}, sınırın (%2) üstünde: sonuç ağa bağlı olabilir.', { v: fmt(change(last)) })}{/if}</p>
    {:else if flags.includes('ağ yetersiz') && !note}
      <p class="msg warn">{t("{n} ağda da sonuç %2'den fazla değişti; sonuç ağa bağlı olabilir. Sonuçlar en sık ağdan.", { n: pick + 1 })}</p>
    {/if}
    {#if row.refine_failed}
      <p class="msg warn">{t('{m}. ağ çözülemedi; sonuçlar {n}. ağdan.', { m: pick + 2, n: pick + 1 })}</p>
    {:else if note}
      <p class="msg warn">{note}</p>
    {/if}
    {#if unknown.length}
      <p class="msg warn">{@html symHtml(t('⚠ Son iki ağ arasındaki değişim hesaplanamadı: {ne}. Yakınsayıp yakınsamadığı bilinmiyor.', { ne: unknownText }))}</p>
    {/if}
    {#if locals.length && row.can_refine}
      <div class="refine">
        <button class="primary" disabled={busy} onclick={() => app.refineMesh()}><Icon name="play" size={16} /> {t('Ağı bir adım daha sıklaştır')}</button>
        <span class="hint">{t('{n}. ağ', { n: pick + 2 })}{row.next_seconds != null ? ` · ${t('tahmini {süre}', { süre: timeRange(row.next_seconds) })}` : ''}</span>
      </div>
      {#if nRefine > 1}<p class="hint">{t('{n} durum sıklaştırılacak', { n: nRefine })}</p>{/if}
    {:else if locals.length && note && !row.refine_failed && row.at_limit}
      <p class="hint">{t('En ince ağa ({n}. ağ) ulaşıldı.', { n: pick + 1 })}</p>
    {/if}
    {#if settledAll && mesh.length > 1}
      <p class="msg ok">{t('✔ {n}. ağda hepsi yakınsadı (sınır %2). Grafik, tablo ve görüntüler bu ağdan.', { n: pick + 1 })}</p>
    {:else if !locals.length && !flags.includes('ağ yakınsamadı') && !flags.includes('ağ yetersiz') && mesh.length > 1 && change(last) != null}
      <p class="msg ok">{t('✔ Ağ {n}. adımda yakınsadı: son iki ağ arasındaki değişim %{v} (sınır %2). Grafik, tablo ve görüntüler bu ağdan.', { n: pick + 1, v: fmt(change(last)) })}</p>
    {/if}
    {#if richText}
      <p class="hint">{@html symHtml(t('Sonsuz ince ağda tahmini değer (Richardson): {değerler}', { değerler: richText }))}</p>
    {/if}
  {/if}
  <p class="hint">{@html symHtml(t('SimLink ağı adım adım sıklaştırır; ana sonuç ({çıktı}) art arda iki ağ arasında en çok %2 değişince durur; kendiliğinden en çok 4 ağ dener.', { çıktı: main }))}{#if locals.length}{' '}{t('Tepe kuvvetinde, bütün modeldeki en yüksek von Mises gerilmesi ve en büyük eşdeğer plastik gerinim de izlenir.')}{/if} {@html symHtml(t('Yatay eksen: eleman sayısı, dikey: {çıktı}.', { çıktı: main }))}</p>
  {:else}<p class="hint">{t('Bu durumun ağ bilgisi yok.')}</p>{/if}
</section>

<style>
  .pad { display: flex; flex-direction: column; gap: 10px; }
  .lead { margin: 0; font-size: 18px; font-weight: 700; line-height: 1.4; }
  .scroll { overflow-x: auto; }
  .hint { margin: 0; font-size: 13px; color: var(--muted); }
  td:first-child { white-space: nowrap; }
  .plot { min-height: 230px; }
  table { border-collapse: collapse; font-size: 13px; width: 100%; }
  th { font-size: 11px; font-weight: 600; color: var(--muted); text-align: left; padding: 6px 10px; border-bottom: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); }
  td { padding: 7px 10px; border-bottom: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); }
  .num { text-align: right; }
  tr.sel td { font-weight: 700; color: var(--accent-ink); }
  .msg { margin: 0; font-size: 13px; }
  .ok { color: var(--ink); }
  .warn { color: var(--warn); }
  .moving { color: var(--warn); font-weight: 700; }
  .refine { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
</style>
