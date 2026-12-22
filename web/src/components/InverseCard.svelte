<script lang="ts">
  import { symHtml, symInHtml } from '../lib/sym';
  import { onMount } from 'svelte';
  import Plotly from 'plotly.js-basic-dist-min';
  import Icon from './Icon.svelte';
  import { app } from '../lib/store.svelte';
  import { rich, t, tr } from '../lib/i18n.svelte';
  import { CALIB_CSV_URL } from '../lib/api';
  import { chartColors, baseLayout, axis, MONO } from '../charts/theme';
  import { fitSummary, hasPostPeak, inverseNote, inverseTimeText, isTensile, splitKnown, TEMPLATE_NAMES } from '../lib/view';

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
  const canStart = $derived(hasTest && postPeak && solvedHere && !app.busy && !app.calibBusy && !app.fitPending);
  const last = $derived(c && c.trials.length ? c.trials[c.trials.length - 1].pct : null);
  const pct = $derived(c ? Math.round((c.i / c.max) * 100) : 0);
  const showPlots = $derived(!!c && !app.calibBusy && (c.new_fd.length > 0 || c.old_fd.length > 0));
  const err = $derived(app.error?.field === 'calibrate' ? tr(app.error.message) : null);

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
      { x: xs(known), y: ys(known), mode: 'lines', name: t('testten biliniyor'), line: { color: k.s1, width: 3 } },
      { x: xs(oldTail), y: ys(oldTail), mode: 'lines', name: t('eski tahmin'), line: { color: k.muted, dash: 'dash', width: 2 } },
      { x: xs(neu.slice(n)), y: ys(neu.slice(n)), mode: 'lines', name: t('bulunan'), line: { color: k.s3, width: 3 } },
    ];
    void Plotly.react(left, mat, lay(t('Plastik gerinim [-]'), t('Gerçek gerilme [MPa]')), CONFIG);
    const hov = 'ΔL %{x:.3f} mm<br>F %{y:.2f} kN<extra></extra>';
    const fd: any[] = [
      { x: xs(c.test_fd), y: ys(c.test_fd), mode: 'lines', name: t('test'), line: { color: k.s2, dash: 'dash', width: 2 }, hovertemplate: hov },
      { x: xs(c.old_fd), y: ys(c.old_fd), mode: 'lines', name: t('eski tahminle'), line: { color: k.muted, width: 2 }, hovertemplate: hov },
      { x: xs(c.new_fd), y: ys(c.new_fd), mode: 'lines', name: t('bulunanla'), line: { color: k.s3, width: 2.5 }, hovertemplate: hov },
    ];
    void Plotly.react(right, fd, lay(t('Uzama (ölçü boyu) [mm]'), t('Kuvvet [kN]')), CONFIG);
  });
</script>

<section class="card pad">
  <h2>{t('Boyun sonrası eğriyi testten bul (ters çözüm)')}</h2>
  <p class="hint">{t('Boyun verdikten sonraki kısım testten doğrudan hesaplanamaz. SimLink bu kısmı değiştirip numuneyi ANSYS\'te tekrar tekrar çeker ve kuvvet–uzama eğrisi teste en yakın olan denemeyi seçer.')} {inverseTimeText(app.templateKey)} {t('Fark: tepeden sonra, aynı gerinimlerde mühendislik gerilmesi farklarının mutlak yüzde ortalaması; %2 ve altı yeterli uyum sayılır.')}</p>

  {#if app.calibBusy && c}
    <div class="run">
      <div class="bar" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
        <span style:width={`${Math.max(pct, 4)}%`}></span>
      </div>
      <p class="line">
        {#if c.state === 'ANSYS açılıyor'}{t('ANSYS açılıyor…')}
        {:else if c.i === 0}{t('Eski tahmin çözülüyor…')}
        {:else}{@html symInHtml(rich(t('Deneme **`{i}`** / en çok {n}', { i: c.i, n: c.max })))}{#if last != null}{' '}{@html symInHtml(rich(t('· testle şu anki fark **`%{v}`**', { v: last.toFixed(1) })))}{/if}{/if}
        <button class="stop" disabled={c.stopping} onclick={() => app.stopCalib()}><Icon name="stop" size={16} /> {t('Durdur')}</button>
      </p>
      {#if c.stopping}<p class="small">{t('Şu anki deneme bitince duracak.')}</p>{/if}
    </div>
  {:else}
    <div class="row">
      <button class="primary" disabled={!canStart} onclick={() => app.startCalib()}><Icon name="play" size={16} /> {t('Boyun sonrası eğriyi testten bul')}</button>
      {#if !hasTest}
        <span class="small">{t('Malzeme bir çekme testinden yüklenmeli (Workbench tablosunda test eğrisi yok).')}</span>
      {:else if !postPeak}
        <span class="small">{t('Testte boyun sonrası yeterli veri yok: en yüksek kuvvetten sonra, kopmadan önce en az 3 nokta gerekli.')}</span>
      {:else if old}
        <span class="small">{t('Ters çözüm için önce bu çalışmayı yeniden Çöz.')}</span>
      {:else if swept}
        <span class="small">{t('Ters çözüm için tarama olmadan tek durum çöz.')}</span>
      {:else if !solvedHere}
        <span class="small">{t('Önce Çöz: numune ölçüleri ve ağ oradan alınır.')}</span>
      {:else if app.fitPending}
        <span class="small">{t('Malzeme güncelleniyor…')}</span>
      {:else if app.busy}
        <span class="small">{t('Çözüm sürüyor.')}</span>
      {:else}
        <span class="small">{t('Hedef: yüklü test eğrisi · en çok 40 deneme')}</span>
      {/if}
    </div>
  {/if}

  {#if err}<p class="msg bad" role="alert">{err}</p>{/if}
  {#if c?.state === 'hata' && c.error}<p class="msg bad" role="alert">{tr(c.error)}</p>{/if}

  {#if showPlots && c}
    {#if c.template !== app.templateKey}
      <p class="msg warn">{t('Bu ters çözüm "{şablon}" modeliyle yapıldı; ekrandaki modelden değil.', { şablon: t(TEMPLATE_NAMES[c.template] ?? '') })}</p>
    {/if}
    <div class="plots">
      <div><h3>{t('Malzeme eğrisi')}</h3><div class="plot" bind:this={left}></div></div>
      <div><h3>{t('Kuvvet – uzama: test ile karşılaştırma')}</h3><div class="plot" bind:this={right}></div>
        <p class="small">{t('Test eğrisi, modelin A₀ ve L₀ değerleriyle kuvvet–uzamaya çevrildi.')}</p></div>
    </div>
    {#if fitSummary(c)}<p class="msg" class:ok={c.best?.settled} class:warn={!c.best?.settled}>{fitSummary(c)}</p>
      <p class="small">{inverseNote(c.template)}</p>
    {/if}
    {#if c.best}
      <div class="row">
        {#if c.best.worse}
          <span class="small">{t('Malzeme olduğu gibi kalıyor; istersen bulunan eğriyi yine de indirebilirsin.')}</span>
        {:else}
        {#if c.stale}
          <span class="small warn">{t('Malzeme değişti; ters çözümü yeniden çalıştır.')}</span>
        {:else if app.calibApplied}
          <span class="chip"><Icon name="check" size={16} /> {t('Bu eğri kullanılıyor')}</span>
        {:else}
          <button class="primary" onclick={() => app.applyCalib()}>{t('Bu eğriyi kullan')}</button>
        {/if}
        {/if}
        <a class="dl" href={CALIB_CSV_URL} download="ters_cozum_egri.csv"><Icon name="download" size={16} /> {t('Eğriyi indir (CSV)')}</a>
        <span class="small">{t('"Bu eğriyi kullan" deyince Çekme numunesi ve Çentikli çekme sekmelerinde malzeme bu eğri olur. Malzeme adımındaki eğri değişmez.')}</span>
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
