<script lang="ts">
  /** Çöz and everything around it: Durdur, progress, why it cannot start, what went wrong. */
  import { symHtml } from '../lib/sym';
  import Icon from './Icon.svelte';
  import { app } from '../lib/store.svelte';
  import { material as malzeme } from '../material/lib/store.svelte';
  import { rich, t, tr } from '../lib/i18n.svelte';
  import { rowNotes } from '../lib/mainSizes';
  import { FLAT_SOLVE_MIN, runCardError, stopText, TEMPLATE_NAMES } from '../lib/view';

  /** start: with Çöz (the sizes); else only a run that is on its way and its errors */
  let { start = false }: { start?: boolean } = $props();

  const job = $derived(app.job);
  const mine = $derived(!!job && job.template === app.templateKey);
  const otherBusy = $derived(app.busy && !mine);
  const needMaterial = $derived(app.templateKey !== 'plate' && !app.material);
  const n = $derived(app.count ? app.count.n - app.count.n_invalid : 1);
  const pct = $derived(job && job.n ? Math.round((job.i / job.n) * 100) : 0);
  const notes = $derived(start ? rowNotes(app) : []);
  /** an error of Çatlak başlangıcı is already in `notes`, with the name of its row */
  const runErr = $derived(start && app.error?.field === 'fracture' ? null : runCardError(app.error));
  const jobErr = $derived(mine && job?.state === 'hata' ? job.error : null);
</script>

<aside class="solve" class:start aria-label={t('Çözüm')}>
  {#if job?.old && !app.busy}
    <div class="old" role="status">
      <b>{t('Eski çalışma açık: {tarih}', { tarih: tr(job.old) })}</b>
      <span>{t('{şablon} · {n} durum. Ağı sıklaştırmak ya da ters çözüm için önce yeniden Çöz.', { şablon: t(TEMPLATE_NAMES[job.template ?? ''] ?? ''), n: job.n })}</span>
      <button onclick={() => app.backToLatest()}>{app.backToTyped ? t('Yazdığım ölçülere dön') : t('Son çözüme dön')}</button>
    </div>
  {/if}
  {#each notes as note}<p class="err" role="alert">{@html symHtml(note)}</p>{/each}
  <div class:solve-foot={start} class:plain={!start}>
  {#if app.busy}
    <button class="stop" disabled={job?.stopping} onclick={() => app.stop()}><Icon name="stop" size={16} /> {t('Durdur')}</button>
    <div class="bar" role="progressbar" aria-label={t('Çözüm')} aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
      <span style:width={`${job?.state === 'ANSYS açılıyor' ? 4 : Math.max(pct, 4)}%`}></span>
    </div>
    <p class="small mono">{t('{i}/{n} durum', { i: job?.i ?? 0, n: job?.n ?? 0 })}</p>
    {#if job?.stopping}<p class="small">{stopText(job)}</p>{/if}
    {#if otherBusy}<p class="small">{t('{şablon} çözümü sürüyor.', { şablon: t(TEMPLATE_NAMES[job?.template ?? ''] ?? '') })}</p>{/if}
  {:else if start}
    <button class="primary go" disabled={needMaterial || app.fitPending || app.calibBusy} onclick={() => app.runStudy()}>{n > 1 ? t('Çöz ({n} durum)', { n }) : t('Çöz')}</button>
    {#if app.fitPending}<p class="small">{t('Malzeme güncelleniyor…')}</p>
    {:else if needMaterial}<p class="small">{malzeme.table && malzeme.tableE === null ? t('E değerini gir.')
      : app.malzemeRefused ? t('Malzeme adımında düzeltilmesi gereken bir değer var.') : t('Önce Malzeme adımında bir test yükle.')}</p>{/if}
    {#if app.calibBusy}<p class="small">{t('Ters çözüm sürüyor; bitince çözebilirsin.')}</p>{/if}
    <p class="small">{@html rich(t('ANSYS lisansı için **İTÜ VPN açık olmalı.**'))}</p>
    {#if app.templateKey === 'flat'}
      <p class="small">{@html rich(t('**Model:** yassı numunenin 3B sekizde biri (katı elemanlar). Çözüm yaklaşık {dk} dakika sürer; yuvarlakta ~1 dakika.', { dk: FLAT_SOLVE_MIN }))}</p>
    {/if}
  {/if}
  {#if runErr}<p class="err" role="alert">{@html symHtml(tr(runErr))}</p>{/if}
  {#if jobErr}<p class="err" role="alert">{@html symHtml(tr(jobErr))}</p>{/if}
  </div>
</aside>

<style>
  .solve { display: flex; flex-direction: column; gap: 8px; }
  .solve:not(:has(> .old, > .err, > .plain > *, > .solve-foot)) { display: none; }
  .start, .plain { display: contents; } /* Çöz keeps to the bottom of the whole panel, not of this box */
  button { display: inline-flex; align-items: center; justify-content: center; gap: 6px; }
  .go { min-height: 50px; font-size: 16px; font-weight: 800; }
  .stop { min-height: 50px; border-radius: 12px; font-size: 16px; font-weight: 700; }
  .bar { height: 6px; border-radius: 3px; background: color-mix(in srgb, var(--ink) 24%, transparent); overflow: hidden; }
  .bar span { display: block; height: 100%; background: var(--ink); transition: width 300ms; }
  .small { margin: 0; font-size: 13px; color: var(--muted); }
  .small :global(b) { color: var(--ink); }
  .err { margin: 0; font-size: 13px; line-height: 1.4; color: var(--bad); }
  .old { background: var(--tint); border-radius: 10px; padding: 10px 12px; display: flex; flex-direction: column; gap: 6px; font-size: 13px; }
  .old span { font-size: 12px; color: var(--muted); }
  .old button { align-self: flex-start; padding: 5px 12px; font-size: 12px; background: var(--card); }
</style>
