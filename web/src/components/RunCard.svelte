<script lang="ts">
  /** What the last run gave: summary, folder, table and report. Çöz itself is in SolveBox. */
  import { tip } from '../lib/tip';
  import { symHtml } from '../lib/sym';
  import Icon from './Icon.svelte';
  import { app } from '../lib/store.svelte';
  import { t, tr } from '../lib/i18n.svelte';
  import { CSV_URL, reportBlob, reportReady, revealRun } from '../lib/api';
  import { reportStem, saveReport, savedText } from '../lib/save';
  import { fmt } from '../lib/format';
  import { hasSavedResults, meshSummary } from '../lib/view';

  let { rows }: { rows: import('../lib/api').CaseRow[] } = $props();

  const job = $derived(app.job);
  const mine = $derived(!!job && job.template === app.templateKey);
  const nOk = $derived(rows.filter((r) => r.status === 'tamam').length);
  const nWarn = $derived(rows.filter((r) => r.flags.length > 0).length);
  const single = $derived(rows.length === 1 && rows[0].status !== 'hata' && rows[0].status !== 'geçersiz' ? rows[0] : null);
  const main = $derived(app.template?.main_output ?? '');
  const mainUnit = $derived(main === 'F_max' ? ' N' : '');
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

<div class="content">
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
</div>

<style>
  .content { display: flex; flex-direction: column; gap: 10px; }
  button { display: inline-flex; align-items: center; justify-content: center; gap: 6px; }
  .mesh { margin: 0; font-size: 13px; font-weight: 600; }
  .small { margin: 0; font-size: 12px; color: var(--muted); }
  .err { margin: 0; font-size: 13px; color: var(--bad); }
  .saved { margin: 0; font-size: 13px; color: var(--accent-ink); }
  .sum { display: flex; gap: 22px; }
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
