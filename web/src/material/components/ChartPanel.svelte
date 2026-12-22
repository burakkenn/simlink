<script lang="ts">
  import { symHtml } from '../../lib/sym';
  import { tip } from '../../lib/tip';
  import { onMount, tick, untrack } from 'svelte';
  import Plotly from 'plotly.js-basic-dist-min';
  import Icon from './Icon.svelte';
  import { lang, t, tr } from '../../lib/i18n.svelte';
  import RangeHandles, { type PlotArea } from './RangeHandles.svelte';
  import Readout from './Readout.svelte';
  import ZoomTools from './ZoomTools.svelte';
  import { material as app } from '../lib/store.svelte';
  import { num } from '../lib/format';
  import { ZoomHistory } from '../lib/history';
  import { chartColors } from '../charts/theme';
  import { elasticView, engFigure, type Figure } from '../charts/eng';
  import { trueFigure } from '../charts/true';
  import { extFigure } from '../charts/ext';

  type Tab = 'eng' | 'true' | 'ext';
  type Rng = { x: [number, number]; y: [number, number] };
  const TABS: [Tab, string, string][] = [
    ['eng', 'Test eğrisi', 'Mühendislik gerilmesi – mühendislik gerinimi (%)'],
    ['true', 'Gerçek eğri', 'Gerçek gerilme – gerçek plastik gerinim'],
    ['ext', 'Boyun sonrası (tahmin)', "UTS'den sonrası için tahmin; ANSYS tablosu buradan devam eder"]];
  const CONFIG = { displayModeBar: false, responsive: true, displaylogo: false, scrollZoom: false };
  const reduced = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  let tab = $state<Tab>('eng');
  let themeTick = $state(0);
  let box: HTMLDivElement;
  let plot: HTMLDivElement & Record<string, any>;
  let canUndo = $state(false);
  let canRedo = $state(false);
  let ro = $state({ show: false, x: '—', y: '—' });

  const res = $derived(app.result);
  const brittle = $derived(res?.brittle ?? false);
  const ext = $derived(res?.charts.ext ?? null);
  /** Only one specimen whose E is measured has a range; the average has one per specimen. */
  const ranged = $derived(tab === 'eng' && !!res && !res.stats && !app.isAverage && app.inputs.E_fixed === null && !res.results.E_fixed);
  let area = $state.raw<PlotArea | null>(null);
  let dragging = $state(false);
  const extNotes = $derived((res?.notes ?? []).filter((n) => n.area === 'uzatma'));
  const alpha = $derived((ext?.alpha_source === 'Z' ? ext.alpha : app.inputs.alpha ?? ext?.alpha) ?? 0.5);

  const fig = $derived.by<Figure | null>(() => {
    void themeTick;
    if (!res) return null;
    const c = chartColors();
    if (tab === 'eng') return engFigure(res, c);
    if (tab === 'true') return trueFigure(res, c);
    return extFigure(res, c);
  });

  // Brittle samples have no plastic part: fall back to the first tab.
  $effect(() => { if (brittle && tab !== 'eng') tab = 'eng'; });

  let history: ZoomHistory<Rng> | null = null;
  let busy = false; // our own relayout calls must not enter the history
  let rendered = false;
  let lastKey = '';
  let lastCount = 0;
  let lastLang = '';
  let queue: Promise<unknown> = Promise.resolve();

  const readRanges = (): Rng => ({
    x: [...plot._fullLayout.xaxis.range] as [number, number],
    y: [...plot._fullLayout.yaxis.range] as [number, number],
  });
  /** The handles stand on the plot: they need its place and its ranges after every change. */
  function measure() {
    const l = plot._fullLayout;
    if (!l?.xaxis?.range) return;
    area = { left: l._size.l, top: l._size.t, width: l._size.w, height: l._size.h, ...readRanges() };
  }
  const sync = () => { canUndo = history?.canUndo ?? false; canRedo = history?.canRedo ?? false; };

  async function relayout(update: Record<string, any>) {
    busy = true;
    try { await Plotly.relayout(plot, update); } finally { busy = false; }
  }

  const eqArr = (a: any, b: any) => {
    if (a === b) return true;
    if (!a || !b || a.length !== b.length) return false;
    for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return false;
    return true;
  };
  function sameData(f: Figure): boolean {
    const cur = plot.data as any[] | undefined;
    if (!cur || cur.length !== f.data.length) return false;
    return f.data.every((d, i) => eqArr(d.x, cur[i].x) && eqArr(d.y, cur[i].y) && (d.name ?? '') === (cur[i].name ?? ''));
  }

  async function draw(f: Figure | null, key: string) {
    if (!f) {
      if (rendered) { Plotly.purge(plot); rendered = false; lastKey = ''; }
      history = null; area = null; sync();
      return;
    }
    f.layout.uirevision = key; // same key keeps the user's zoom across data updates
    const now = lang();
    if (rendered && key === lastKey && now !== lastLang && history) {
      // another language: every label is new, the zoom and its history stay
      const r = readRanges();
      Object.assign(f.layout.xaxis, { range: r.x, autorange: false });
      Object.assign(f.layout.yaxis, { range: r.y, autorange: false });
      busy = true;
      try { await Plotly.react(plot, f.data, f.layout, CONFIG); } finally { busy = false; }
      lastLang = now; lastCount = f.data.length;
      return;
    }
    if (rendered && key === lastKey && f.data.length === lastCount && sameData(f)) {
      // Only the band/annotations moved: no animation, just relayout.
      const upd: Record<string, any> = { shapes: f.layout.shapes ?? [], annotations: f.layout.annotations ?? [] };
      await relayout(upd);
      return;
    }
    if (rendered && key === lastKey && f.data.length === lastCount && !reduced()) {
      const unzoomed = !history?.canUndo;
      await Plotly.animate(plot, { data: f.data.map((d) => ({ x: d.x, y: d.y })), traces: f.data.map((_, i) => i) },
        { transition: { duration: 220, easing: 'cubic-out' }, frame: { duration: 220, redraw: false } });
      const names = f.data.map((d) => d.name ?? '');
      if (names.some((n, i) => n !== plot.data[i]?.name)) await Plotly.restyle(plot, { name: names });
      const upd: Record<string, any> = { shapes: f.layout.shapes ?? [], annotations: f.layout.annotations ?? [] };
      if (unzoomed) {
        for (const a of ['xaxis', 'yaxis']) {
          const r = f.layout[a].range;
          if (r) upd[`${a}.range`] = r; else upd[`${a}.autorange`] = true;
        }
      }
      await relayout(upd);
      if (unzoomed) { history = new ZoomHistory(readRanges()); sync(); }
      return;
    }
    busy = true;
    try { await Plotly.react(plot, f.data, f.layout, CONFIG); } finally { busy = false; }
    if (!rendered) hook();
    rendered = true; lastKey = key; lastLang = now; lastCount = f.data.length;
    history = new ZoomHistory(readRanges());
    sync();
  }

  function hook() {
    plot.on('plotly_afterplot', measure);
    measure();
    plot.on('plotly_hover', (ev: any) => {
      const p = ev.points?.[0];
      if (!p) return;
      ro = tab === 'eng' ? { show: true, x: `${num(p.x, 2)} %`, y: `${num(p.y, 0)} MPa` }
        : { show: true, x: num(p.x, 4), y: `${num(p.y, 0)} MPa` };
    });
    plot.on('plotly_unhover', () => { ro.show = false; });
    plot.on('plotly_relayout', (ev: Record<string, unknown>) => {
      if (busy || !history || !Object.keys(ev).some((k) => k.startsWith('xaxis') || k.startsWith('yaxis'))) return;
      history.push(readRanges());
      sync();
    });
  }

  // Latest-wins: while a draw runs, only the newest requested state is kept.
  let pending: { f: Figure | null; key: string } | null = null;
  let pumping = false;
  function schedule(f: Figure | null, key: string) {
    pending = { f, key };
    if (pumping) return;
    pumping = true;
    queue = (async () => {
      try {
        while (pending) {
          const p = pending;
          pending = null;
          try { await draw(p.f, p.key); } catch { /* ignore */ }
        }
      } finally { pumping = false; }
    })();
  }

  $effect(() => {
    const f = fig;
    const key = `${tab}|${themeTick}|${res?.stats ? 'avg' : 'one'}`;
    untrack(() => schedule(f, key));
  });

  function go(r: Rng) {
    void relayout({ 'xaxis.range': [...r.x], 'yaxis.range': [...r.y] }).then(sync);
  }
  const undo = () => { if (history?.canUndo) go(history.undo()); };
  const redo = () => { if (history?.canRedo) go(history.redo()); };
  function showAll() {
    if (!history) return;
    const first = history.initial;
    if (history.current !== first) history.push(first);
    go(first);
  }

  function showElastic() {
    if (!history || !res) return;
    const v = elasticView(res);
    history.push(v);
    go(v);
  }

  let fade: Animation | null = null;
  let switchToken = 0;
  async function setTab(t: Tab) {
    if (t === tab) return;
    if (reduced()) { tab = t; return; }
    const mine = ++switchToken; // a newer click wins; older ones only set their tab and stop
    fade?.cancel();
    fade = box.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 60, easing: 'ease-in', fill: 'forwards' });
    await fade.finished.catch(() => {});
    tab = t;
    ro.show = false;
    if (mine !== switchToken) return;
    await tick();
    await queue;
    if (mine !== switchToken) return;
    fade?.cancel();
    fade = box.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 60, easing: 'ease-out' });
  }

  onMount(() => {
    const mo = new MutationObserver(() => { themeTick++; });
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    // the place of the curve also changes without the window: hidden while Simülasyon is open, shorter over the α slider
    const size = new ResizeObserver(() => { if (rendered && plot.clientWidth) void Plotly.Plots.resize(plot); });
    size.observe(plot);
    return () => { mo.disconnect(); size.disconnect(); if (rendered) Plotly.purge(plot); };
  });

  const disabledTip = 'Plastik bölge bu kayıttan belirlenemedi.';
  const isDisabled = (t: Tab) => brittle && t !== 'eng';
</script>

<div class="chart">
  <div class="plot-box" bind:this={box}>
    <div class="plot" class:dim={app.pending && !dragging} class:hidden={!fig} bind:this={plot}></div>
    {#if !res}
      <div class="skeleton" aria-hidden="true"></div>
    {:else if !fig}
      <p class="empty">{t('UTS sonrası ekstrapolasyon hesaplanamadı.')}</p>
    {/if}
    {#if fig}
      <Readout sym={tab === 'eng' ? 'ε' : 'εp'} show={ro.show && !dragging} x={ro.x} y={ro.y} />
      {#if ranged && area && res}
        <RangeHandles {area} strain={res.charts.eng.strain} stress={res.charts.eng.stress} value={app.inputs.range} auto={res.auto_range}
          max={Math.ceil(res.stress_max)} bind:dragging onchange={(r) => app.setInput('range', r)} />
      {/if}
    {/if}
  </div>

  {#if tab === 'ext' && res}
    <div class="foot">
      <label for="alpha">{t('α (Swift payı)')}</label>
      <input id="alpha" class="slide" type="range" min="0" max="1" step="0.05" value={alpha} style:--p={`${alpha * 100}%`}
        disabled={!ext || ext.alpha_source === 'Z'}
        oninput={(e) => app.setInput('alpha', parseFloat(e.currentTarget.value))} />
      <span class="val">{num(alpha, 2)}</span>
      {#if ext?.alpha_source === 'Z'}<span class="note">{ext.alpha_status === 'clipped' ? t("Z'ye göre sınırlandı") : ext.alpha_status === 'undetermined' ? t('varsayılan') : t("Z'den bulundu")}</span>
      {:else if ext}<span class="note">{t('Kesikli çizgi = tahmin.')}</span>{/if}
    </div>
    {#each extNotes as n}
      <p class="msg" class:warn={n.kind === 'uyarı'}><Icon name={n.kind === 'uyarı' ? 'warn' : 'info'} size={15} />{tr(n.text)}</p>
    {/each}
  {/if}

  <div class="under">
    <div class="tabs" role="tablist" aria-label={t('Grafik sekmeleri')}>
      {#each TABS as [id, label, what]}
        <span use:tip={isDisabled(id) ? t(disabledTip) : t(what)}>
          <button type="button" class="word" class:on={tab === id} role="tab" aria-selected={tab === id} disabled={!res || isDisabled(id)} onclick={() => setTab(id)}>{t(label)}</button>
        </span>
      {/each}
    </div>
    {#if fig}<ZoomTools {canUndo} {canRedo} onundo={undo} onredo={redo} onreset={showAll} onelastic={tab === 'eng' ? showElastic : null} />{/if}
  </div>
</div>

<style>
  .chart { display: flex; flex-direction: column; height: 100%; min-height: 0; }
  .plot-box { position: relative; flex: 1; min-height: 0; }
  .plot { position: absolute; inset: 0; transition: opacity 150ms; }
  .plot.dim { opacity: 0.55; }
  .plot.hidden { visibility: hidden; }
  .skeleton { position: absolute; inset: 22px 14px 60px 56px; border: solid var(--muted); border-width: 0 0 1.2px 1.2px; opacity: 0.6; }
  .empty { position: absolute; inset: 0; display: grid; place-items: center; color: var(--muted); margin: 0; font-size: 16px; }
  .foot { display: flex; align-items: center; gap: 4px 14px; flex-wrap: wrap; min-height: 40px; padding-left: 56px; font-size: 14px; }
  .foot label { font-weight: 700; }
  .foot input { width: 200px; }
  .val { min-width: 36px; font-weight: 800; font-variant-numeric: tabular-nums; }
  .note { color: var(--muted); }
  .msg { display: flex; align-items: center; gap: 8px; margin: 2px 0 0; padding-left: 56px; font-size: 13px; color: var(--muted); }
  .msg :global(svg) { flex: none; }
  .msg.warn { color: var(--warn); }
  .under { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0 20px; padding-left: 56px; }
  .tabs { display: flex; flex-wrap: wrap; gap: 0 26px; }
  .tabs button { font-size: 16px; }
  @media (max-width: 1199px) { .tabs { gap: 0 16px; } .tabs button { font-size: 15px; } }
</style>
