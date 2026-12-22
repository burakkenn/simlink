<script lang="ts">
  import { tip } from '../lib/tip';
  import { symHtml, symInHtml } from '../lib/sym';
  import Icon from './Icon.svelte';
  import { app } from '../lib/store.svelte';
  import { rich, t, tr } from '../lib/i18n.svelte';
  import { CSV_URL, reportBlob, reportReady, revealRun } from '../lib/api';
  import { reportStem, saveReport, savedText } from '../lib/save';
  import { fmt } from '../lib/format';
  import { hasSavedResults, isTensile, meshSummary, runCardError, stopText, TEMPLATE_NAMES } from '../lib/view';

  let { rows }: { rows: import('../lib/api').CaseRow[] } = $props();

  const job = $derived(app.job);
  const mine = $derived(!!job && job.template === app.templateKey);
  const otherBusy = $derived(app.busy && !mine);
  const fromMalzeme = $derived(isTensile(app.templateKey));
  const needMaterial = $derived(app.templateKey !== 'plate' && (!app.material || (fromMalzeme && !app.fromFit)));
  const n = $derived(app.count ? app.count.n - app.count.n_invalid : 1);
  const pct = $derived(job && job.n ? Math.round((job.i / job.n) * 100) : 0);
  const nOk = $derived(rows.filter((r) => r.status === 'tamam').length);
  const nWarn = $derived(rows.filter((r) => r.flags.length > 0).length);
  const single = $derived(rows.length === 1 && rows[0].status !== 'hata' && rows[0].status !== 'geçersiz' ? rows[0] : null);
  const main = $derived(app.template?.main_output ?? '');
  const mainUnit = $derived(main === 'F_max' ? ' N' : '');
  const runErr = $derived(runCardError(app.error));
  const final = $derived(mine && hasSavedResults(job, rows));
  let saving = $state(false);
  let revealErr = $state<string | null>(null);
  async function reveal() {
    if (!job?.folder) return;
    revealErr = null;
    try { await revealRun(job.folder); } catch (e) { revealErr = e instanceof Error ? e.message : String(e); }
  }
  let reportErr: string | null = $state(null);
  let savedMsg = $state('');
  let can = $state({ pdf: true });
  $effect(() => {
    if (final && job?.folder) reportReady().then((r) => { can = r; }).catch(() => {});
  });
  $effect(() => {
    void job?.folder;
    savedMsg = ''; // a new run: the confirmation was about the old report
  });

  async function saveRep() {
    if (!job?.folder) return;
    saving = true;
    reportErr = null;
    savedMsg = '';
    try {
      savedMsg = savedText(await saveReport(reportStem(job.folder), reportBlob, undefined, can));
    } catch (e) {
      reportErr = e instanceof Error ? e.message : String(e);
    } finally {
      saving = false;
    }
  }
</script>

<section class="card pad">
  <h2>{t('Çözüm')}</h2>
  {#if job?.old && !app.busy}
    <div class="old" role="status">
      <b>{t('Eski çalışma açık: {tarih}', { tarih: tr(job.old) })}</b>
      <span>{t('{şablon} · {n} durum. Ağı sıklaştırmak ya da ters çözüm için önce yeniden Çöz.', { şablon: t(TEMPLATE_NAMES[job.template ?? ''] ?? ''), n: job.n })}</span>
      <button onclick={() => app.backToLatest()}>{t('Son çözüme dön')}</button>
    </div>
  {/if}
  {#if app.busy}
    <button class="stop" disabled={job?.stopping} onclick={() => app.stop()}><Icon name="stop" size={16} /> {t('Durdur')}</button>
    <div class="bar" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
      <span style:width={`${job?.state === 'ANSYS açılıyor' ? 4 : Math.max(pct, 4)}%`}></span>
    </div>
    <p class="small mono">{t('{i}/{n} durum', { i: job?.i ?? 0, n: job?.n ?? 0 })}</p>
    {#if job?.stopping}<p class="small">{stopText(job)}</p>{/if}
    {#if otherBusy}<p class="small">{t('{şablon} çözümü sürüyor.', { şablon: t(TEMPLATE_NAMES[job?.template ?? ''] ?? '') })}</p>{/if}
  {:else}
    <button class="primary go" disabled={needMaterial || app.fitPending || app.calibBusy} onclick={() => app.runStudy()}>
      <Icon name="play" size={16} /> {n > 1 ? t('Çöz ({n} durum)', { n }) : t('Çöz')}
    </button>
    {#if app.fitPending}<p class="small">{t('Malzeme güncelleniyor…')}</p>
    {:else if needMaterial}<p class="small">{fromMalzeme ? t('Önce Malzeme adımında bir test yükle.') : app.file ? t('Malzeme kartındaki eksikleri tamamla (⚠ işaretli satır).') : t('Önce malzemeyi yükle.')}</p>{/if}
    {#if app.calibBusy}<p class="small">{t('Ters çözüm sürüyor; bitince çözebilirsin.')}</p>{/if}
    <p class="small">{@html rich(t('ANSYS lisansı için **İTÜ VPN açık olmalı.**'))}</p>
  {/if}

  {#if runErr}<p class="err" role="alert">{@html symHtml(tr(runErr))}</p>{/if}
  {#if mine && job?.state === 'hata' && job.error}<p class="err" role="alert">{@html symHtml(tr(job.error))}</p>{/if}

  {#if mine && rows.length}
    <div class="sum">
      <div><span class="big mono">{nOk}/{rows.length}</span><span class="lbl">{t('durum tamam')}</span></div>
      <div><span class="big mono" class:warn={nWarn > 0}>{nWarn}</span><span class="lbl">{t('uyarılı')}</span></div>
    </div>
    {#if single && single.outputs[main] != null}
      <p class="main"><span class="lbl">{@html symHtml(main)}</span> <span class="mono">{fmt(single.outputs[main])}{mainUnit}</span></p>
    {/if}
    {#if meshSummary(rows, main)}<p class="mesh">{@html symHtml(meshSummary(rows, main))}</p>{/if}
    {#if job?.state === 'durduruldu'}<p class="small">{t('Çalışma durduruldu; çözülenler kaydedildi.')}</p>{/if}
  {/if}
  {#if final && job?.folder}
    <button type="button" class="dl reveal" use:tip={job.folder} onclick={reveal}><Icon name="folder" size={16} /> {t('Klasörü aç')}</button>
    {#if revealErr}<p class="err" role="alert">{tr(revealErr)}</p>{/if}
    <a class="dl" href={CSV_URL} download="results.csv"><Icon name="download" size={16} /> {t('Sonuç tablosunu indir (CSV)')}</a>
    <div class="rep">
      <button class="primary" disabled={saving} onclick={saveRep}><Icon name="file" size={16} /> {saving ? t('Rapor hazırlanıyor…') : t('Raporu kaydet')}</button>
      <p class="small">{can.pdf ? t('PDF ya da Word: girdiler, malzeme, ağ, sonuçlar, grafikler ve görüntüler tek belgede.')
        : t('Word (PDF için Edge gerekli): girdiler, malzeme, ağ, sonuçlar, grafikler ve görüntüler tek belgede.')}</p>
      {#if reportErr}<p class="err" role="alert">{tr(reportErr)}</p>{/if}
      {#if savedMsg}<p class="saved" role="status">{tr(savedMsg)}</p>{/if}
    </div>
  {/if}
</section>

<style>
  .pad { padding: 16px 18px; display: flex; flex-direction: column; gap: 10px; }
  h2 { margin: 0; font-size: 15px; }
  button { display: inline-flex; align-items: center; justify-content: center; gap: 6px; }
  .go { padding: 10px 16px; font-weight: 600; }
  .stop { padding: 10px 16px; }
  .bar { height: 6px; border-radius: 3px; background: var(--field); overflow: hidden; }
  .bar span { display: block; height: 100%; background: var(--accent); transition: width 300ms; }
  .mesh { margin: 0; font-size: 13px; font-weight: 600; }
  .small { margin: 0; font-size: 12px; color: var(--muted); }
  .old { background: var(--tint); border-radius: 10px; padding: 10px 12px; display: flex; flex-direction: column; gap: 6px; font-size: 13px; }
  .old span { font-size: 12px; color: var(--muted); }
  .old button { align-self: flex-start; padding: 5px 12px; font-size: 12px; }
  .small b { color: var(--ink); }
  .err { margin: 0; font-size: 13px; color: var(--bad); }
  .saved { margin: 0; font-size: 13px; color: var(--accent-ink); }
  .sum { display: flex; gap: 22px; border-top: 1px solid var(--line); padding-top: 10px; }
  .sum div { display: flex; flex-direction: column; }
  .big { font-size: 22px; font-weight: 500; }
  .big.warn { color: var(--warn); }
  .lbl { font-size: 11px; font-weight: 600; color: var(--muted); letter-spacing: 0.02em; }
  .main { margin: 0; display: flex; align-items: baseline; gap: 8px; }
  .main .mono { font-size: 18px; }
  .reveal { align-self: flex-start; background: transparent; padding: 0; font: inherit; font-size: 13px; font-weight: 600; }
  .rep { display: flex; flex-direction: column; align-items: flex-start; gap: 6px; }
  .rep button { padding: 8px 14px; font-weight: 600; }
  .dl { display: inline-flex; align-items: center; gap: 6px; color: var(--accent-ink); font-weight: 600; text-decoration: none; font-size: 13px; }
</style>
