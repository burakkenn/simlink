<script lang="ts">
  import { onMount } from 'svelte';
  import Plotly from 'plotly.js-basic-dist-min';
  import Icon from './Icon.svelte';
  import { app } from '../lib/store.svelte';
  import { CALIB_CSV_URL } from '../lib/api';
  import { chartColors, baseLayout, axis, MONO } from '../charts/theme';
  import { fitSummary, hasPostPeak, inverseNote, inverseTimeText, isTensile, splitKnown } from '../lib/view';

  let left: HTMLDivElement | undefined = $state();
  let right: HTMLDivElement | undefined = $state();
  let themeTick = $state(0);
  const CONFIG = { displayModeBar: false, responsive: true, displaylogo: false };

  const c = $derived(app.calib);
  const job = $derived(app.job);
  const hasTest = $derived(!!app.material?.test_curve);
  const postPeak = $derived(hasPostPeak(app.material?.test_curve));
  const swept = $derived(!!job && job.template === app.templateKey && job.rows.length > 1);
  const old = $derived(!!job?.old && job.template === app.templateKey);
  const solvedHere = $derived(!swept && !old && !!job && job.template === app.templateKey && isTensile(job.template) && job.state === 'bitti' && job.rows[0]?.status === 'tamam');
  const canStart = $derived(hasTest && postPeak && solvedHere && !app.busy && !app.calibBusy);
  const last = $derived(c && c.trials.length ? c.trials[c.trials.length - 1].pct : null);
  const pct = $derived(c ? Math.round((c.i / c.max) * 100) : 0);
  const showPlots = $derived(!!c && !app.calibBusy && (c.new_fd.length > 0 || c.old_fd.length > 0));
  const err = $derived(app.error?.field === 'calibrate' ? app.error.message : null);

  onMount(() => {
    const mo = new MutationObserver(() => themeTick++);
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    return () => { mo.disconnect(); if (left) Plotly.purge(left); if (right) Plotly.purge(right); };
  });

  const xs = (p: [number, number][]) => p.map((q) => q[0]);
  const ys = (p: [number, number][]) => p.map((q) => q[1]);

  $effect(() => {
    void themeTick;
    if (!showPlots || !c || !left || !right) return;
    const k = chartColors();
    const lay = (xt: string, yt: string) => ({ ...baseLayout(k), height: 300, xaxis: axis(k, xt, false),
      yaxis: axis(k, yt, true), hoverlabel: { font: { family: MONO } } });
    const neu = c.new_table, old = c.old_table;
    const n = splitKnown(old, neu);
    const known = neu.length ? neu.slice(0, n + 1) : old;
    const from = neu.length ? neu[n][0] : Infinity;
    const oldTail = neu.length ? [neu[n], ...old.filter((q) => q[0] > from)] : [];
    const mat: any[] = [
      { x: xs(known), y: ys(known), mode: 'lines', name: 'testten biliniyor', line: { color: k.s1, width: 3 } },
      { x: xs(oldTail), y: ys(oldTail), mode: 'lines', name: 'eski tahmin', line: { color: k.muted, dash: 'dash', width: 2 } },
      { x: xs(neu.slice(n)), y: ys(neu.slice(n)), mode: 'lines', name: 'bulunan', line: { color: k.s3, width: 3 } },
    ];
    void Plotly.react(left, mat, lay('Plastik gerinim [-]', 'Gerçek gerilme [MPa]'), CONFIG);
    const hov = 'ΔL %{x:.3f} mm<br>F %{y:.2f} kN<extra></extra>';
    const fd: any[] = [
      { x: xs(c.test_fd), y: ys(c.test_fd), mode: 'lines', name: 'test', line: { color: k.s2, dash: 'dash', width: 2 }, hovertemplate: hov },
      { x: xs(c.old_fd), y: ys(c.old_fd), mode: 'lines', name: 'eski tahminle', line: { color: k.muted, width: 2 }, hovertemplate: hov },
      { x: xs(c.new_fd), y: ys(c.new_fd), mode: 'lines', name: 'bulunanla', line: { color: k.s3, width: 2.5 }, hovertemplate: hov },
    ];
    void Plotly.react(right, fd, lay('Uzama (ölçü boyu) [mm]', 'Kuvvet [kN]'), CONFIG);
  });
</script>

<section class="card pad">
  <h2>Boyun sonrası eğriyi testten bul (ters çözüm)</h2>
  <p class="hint">Boyun verdikten sonraki kısım testten doğrudan hesaplanamaz. SimLink bu kısmı değiştirip numuneyi
    ANSYS'te tekrar tekrar çeker; kuvvet–uzama eğrisi teste oturunca durur. {inverseTimeText(app.templateKey)}</p>

  {#if app.calibBusy && c}
    <div class="run">
      <div class="bar" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
        <span style:width={`${Math.max(pct, 4)}%`}></span>
      </div>
      <p class="line">
        {#if c.state === 'ANSYS açılıyor'}ANSYS açılıyor…
        {:else if c.i === 0}Eski tahmin çözülüyor…
        {:else}Deneme <b class="mono">{c.i}</b> / en çok {c.max}{#if last != null} · testle şu anki fark <b class="mono">%{last.toFixed(1)}</b>{/if}{/if}
        <button class="stop" disabled={c.stopping} onclick={() => app.stopCalib()}><Icon name="stop" size={16} /> Durdur</button>
      </p>
      {#if c.stopping}<p class="small">Şu anki deneme bitince duracak.</p>{/if}
    </div>
  {:else}
    <div class="row">
      <button class="primary" disabled={!canStart} onclick={() => app.startCalib()}><Icon name="play" size={16} /> Boyun sonrası eğriyi testten bul</button>
      {#if !hasTest}
        <span class="small">Malzeme bir çekme testinden yüklenmeli (Workbench tablosunda test eğrisi yok).</span>
      {:else if !postPeak}
        <span class="small">Testte boyun sonrası veri yok: test eğrisi en yüksek kuvvette bitiyor.</span>
      {:else if old}
        <span class="small">Ters çözüm için önce bu çalışmayı yeniden Çöz.</span>
      {:else if swept}
        <span class="small">Ters çözüm için tarama olmadan tek durum çöz.</span>
      {:else if !solvedHere}
        <span class="small">Önce Çöz: numune ölçüleri ve ağ oradan alınır.</span>
      {:else if app.busy}
        <span class="small">Çözüm sürüyor.</span>
      {:else}
        <span class="small">Hedef: yüklü test eğrisi · en çok 40 deneme</span>
      {/if}
    </div>
  {/if}

  {#if err}<p class="msg bad" role="alert">{err}</p>{/if}
  {#if c?.state === 'hata' && c.error}<p class="msg bad" role="alert">{c.error}</p>{/if}

  {#if showPlots && c}
    <div class="plots">
      <div><h3>Malzeme eğrisi</h3><div class="plot" bind:this={left}></div></div>
      <div><h3>Kuvvet – uzama: test ile karşılaştırma</h3><div class="plot" bind:this={right}></div></div>
    </div>
    {#if fitSummary(c)}<p class="msg" class:ok={c.best?.settled} class:warn={!c.best?.settled}>{fitSummary(c)}</p>
      <p class="small">{inverseNote(c.template)}</p>
    {/if}
    {#if c.best}
      <div class="row">
        {#if c.best.worse}
          <span class="small">Malzeme olduğu gibi kalıyor; istersen bulunan eğriyi yine de indirebilirsin.</span>
        {:else}
        {#if c.stale}
          <span class="small warn">Malzeme değişti; ters çözümü yeniden çalıştır.</span>
        {:else if app.calibApplied}
          <span class="chip"><Icon name="check" size={16} /> Bu eğri kullanılıyor</span>
        {:else}
          <button class="primary" onclick={() => app.applyCalib()}>Bu eğriyi kullan</button>
        {/if}
        {/if}
        <a class="dl" href={CALIB_CSV_URL} download="ters_cozum_egri.csv"><Icon name="download" size={16} /> Eğriyi indir (CSV)</a>
        <span class="small">"Kullan" deyince Çekme ve Çentikli sekmelerinde malzeme bu eğri olur. MaterialFit dosyası değişmez.</span>
      </div>
    {/if}
  {/if}
</section>

<style>
  .pad { padding: 16px 18px; display: flex; flex-direction: column; gap: 12px; }
  h2 { margin: 0; font-size: 15px; }
  h3 { margin: 0; font-size: 13px; }
  .hint, .small { margin: 0; font-size: 12px; color: var(--muted); }
  .row { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 12px; }
  .run { border: 1px dashed var(--line); border-radius: 10px; padding: 10px 12px; display: flex; flex-direction: column; gap: 8px; }
  .bar { height: 8px; border-radius: 999px; background: var(--line); overflow: hidden; }
  .bar span { display: block; height: 100%; background: var(--accent); transition: width 0.3s; }
  .line { margin: 0; font-size: 13px; display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
  .plots { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
  .plot { min-height: 300px; }
  .msg { margin: 0; font-size: 13px; }
  .msg.ok { color: var(--ink); }
  .msg.warn, .warn { color: var(--warn); }
  .msg.bad { color: var(--bad); }
  .chip { display: inline-flex; align-items: center; gap: 6px; padding: 6px 12px; border-radius: 999px;
    background: var(--tint); color: var(--accent-ink); font-weight: 600; font-size: 13px; }
  .dl { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; color: var(--accent-ink); }
  @media (max-width: 899px) { .plots { grid-template-columns: 1fr; } }
</style>
