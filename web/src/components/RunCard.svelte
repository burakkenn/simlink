<script lang="ts">
  /** What can be done with the result: the report, the way back, the folder and the table. */
  import { tip } from '../lib/tip';
  import { app } from '../lib/store.svelte';
  import { t, tr } from '../lib/i18n.svelte';
  import { csvBlob, reportReady, revealRun } from '../lib/api';
  import { report } from '../lib/report.svelte';
  import { browserDownload } from '../lib/save';
  import { hasSavedResults } from '../lib/view';

  const folder = $derived(app.rows.length && hasSavedResults(app.job, app.rows) ? app.job?.folder ?? null : null);
  const said = $derived(report.of(folder));
  let can = $state({ pdf: true });
  /** what a button of the last line could not do */
  let linkErr = $state<string | null>(null);
  $effect(() => {
    if (folder) reportReady().then((r) => { can = r; }).catch(() => {});
  });

  /** the end of the panel is out of sight: rows go on behind the buttons */
  let end = $state<HTMLElement>();
  let more = $state(false);
  $effect(() => {
    if (!end) return;
    const seen = new IntersectionObserver(([e]) => { more = !e.isIntersecting; },
      { root: end.closest('.panel'), rootMargin: '0px 0px 20px' }); // a few pixels hide no row
    seen.observe(end);
    return () => seen.disconnect();
  });

  async function attempt(what: () => Promise<unknown>) {
    linkErr = null;
    try { await what(); } catch (e) { linkErr = e instanceof Error ? e.message : String(e); }
  }
  const reveal = () => attempt(() => revealRun(folder!));
  const table = () => attempt(async () => browserDownload(await csvBlob(folder!), 'results.csv'));
</script>

<div class="acts" class:more>
  <div class="two">
    {#if folder}
      <button class="primary" disabled={report.saving} onclick={() => report.save(folder, can)}
        use:tip={can.pdf ? t('PDF ya da Word: girdiler, malzeme, ağ, sonuçlar, grafikler ve görüntüler tek belgede.')
          : t('Word (PDF için Edge gerekli): girdiler, malzeme, ağ, sonuçlar, grafikler ve görüntüler tek belgede.')}>{report.saving ? t('Rapor hazırlanıyor…') : t('Raporu kaydet')}</button>
    {/if}
    <button class="back" data-first onclick={() => app.show('sizes')}>{t('Ölçülere dön')}</button>
  </div>
  {#if said.error}<p class="err" role="alert">{tr(said.error)}</p>{/if}
  {#if said.saved}<p role="status">{tr(said.saved)}</p>{/if}
  {#if folder}
    <div class="links">
      <button class="link" use:tip={folder} onclick={reveal}>{t('Klasörü aç')}</button>
      <button class="link" use:tip={t('Sonuç tablosunu indir (CSV)')} onclick={table}>{t('Tabloyu indir')}</button>
    </div>
    {#if linkErr}<p class="err" role="alert">{tr(linkErr)}</p>{/if}
  {/if}
</div>
<div class="end" bind:this={end}></div>

<style>
  .acts { display: flex; flex-direction: column; gap: 8px; }
  /* the buttons stay in sight when warnings make the panel longer than the window */
  @media (min-width: 1000px) { .acts { position: sticky; bottom: 0; padding: 6px 0 4px; background: var(--bg); transition: background-color 150ms; }
    .more::before { content: ''; position: absolute; left: 0; right: 0; bottom: 100%; height: 44px; pointer-events: none;
      background: linear-gradient(to top, var(--bg) 8%, transparent); }
  }
  .end { height: 1px; margin-top: -1px; }
  .two { display: flex; gap: 12px; }
  .two button { flex: 1; min-height: 46px; border-radius: 12px; font-size: 16px; font-weight: 800; }
  .back { border: 1.5px solid var(--ink); background: none; }
  .links { display: flex; justify-content: center; gap: 22px; }
  p { margin: 0; font-size: 13px; }
  .err { color: var(--bad); }
</style>
