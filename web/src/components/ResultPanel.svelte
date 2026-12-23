<script lang="ts">
  /** "Sonuç": what came out in one sentence, the curve with its scrubber, the colour scale, and a row for everything else. */
  import CasePicker from './CasePicker.svelte';
  import ChartPanel from './ChartPanel.svelte';
  import ColourScale from './ColourScale.svelte';
  import Dialog from './Dialog.svelte';
  import ResultCurve from './ResultCurve.svelte';
  import RowLink from './RowLink.svelte';
  import RunCard from './RunCard.svelte';
  import SolveBox from './SolveBox.svelte';
  import { symHtml } from '../lib/sym';
  import { app } from '../lib/store.svelte';
  import { t } from '../lib/i18n.svelte';
  import { resultRows, RESULT_NAMES, rowText } from '../lib/resultRows';
  import { judge } from '../lib/verdict';
  import { solved, TEMPLATE_NAMES } from '../lib/view';

  /** scale: the colours of the 3D are on screen (a picture brings its own scale); loading: they are on their way,
   *  and their place is kept so that the rows below stand still */
  let { scale, loading }: { scale: boolean; loading: boolean } = $props();

  const key = $derived(app.templateKey);
  const rows = $derived(app.rows);
  const look = $derived(app.look);
  const said = $derived(look.row ? judge(look.row, key) : null);
  const nOk = $derived(rows.filter((r) => r.status === 'tamam').length);
  const nWarn = $derived(rows.filter((r) => r.flags.length > 0).length);
  const max = $derived(look.scene?.max[look.kind]);
  let big = $state(false);
</script>

<div class="sum">
  <div class="nav"><button class="word" data-first onclick={() => app.show('sizes')}>‹ {t('Ölçülere dön')}</button></div>
  <h2 tabindex="-1">{t(TEMPLATE_NAMES[key])}</h2>
  <SolveBox />
  {#if rows.length > 1}
    <div class="cases">
      <CasePicker />
      <span>{t('{k}/{#n} durum tamam', { k: nOk, n: rows.length })}{#if nWarn}{' · '}<b>{t('{n} uyarılı', { n: nWarn })}</b>{/if}</span>
    </div>
  {/if}
  {#if said}
    <div class="verdict" role="status">
      <p class="main">{@html symHtml(said.main)}</p>
      {#if app.outdated}<p class="warn"><span aria-hidden="true">⚠</span> {t('Bu sonuç, şu anki ölçü ya da malzemeyle çözülmedi.')}</p>{/if}
      {#each said.warn as w, i (i)}<p class="warn"><span aria-hidden="true">⚠</span> {@html symHtml(w)}</p>{/each}
    </div>
  {:else}<p class="note">{t('Bu numune için henüz sonuç yok; yalnızca karşılaştırılan çalışma görünüyor.')}</p>{/if}
  {#if app.job?.state === 'durduruldu' && rows.length}<p class="note">{t('Çalışma durduruldu; çözülenler kaydedildi.')}</p>{/if}
  {#if solved(rows).length || app.hasOverlay}<ResultCurve row={look.row} {loading} onbig={() => (big = true)} />{/if}
  {#if scale && max !== undefined}<ColourScale kind={look.kind} {max} />
  {:else if loading}<div class="kept"><ColourScale kind={look.kind} max={0} /></div>{/if}
  {#if rows.length}
    <div class="rows">
      {#each resultRows(key, !!app.material || !!app.calib?.best) as page (page)}
        {@const s = rowText(page, app)}
        <RowLink {page} name={t(RESULT_NAMES[page])} state={s.text} bad={s.bad} onclick={() => app.openPage(page)} />
      {/each}
    </div>
  {/if}
  <RunCard />
</div>
{#if big}<Dialog label={t('Büyük grafik')} onclose={() => (big = false)}><ChartPanel {rows} /></Dialog>{/if}

<style>
  .sum { display: flex; flex-direction: column; gap: 8px; }
  .nav { display: flex; margin-bottom: -6px; }
  .nav button { font-size: 16px; }
  .rows :global(.row-link) { min-height: 42px; }
  h2 { margin: 0; font-size: 34px; font-weight: 800; letter-spacing: -0.035em; line-height: 1.1; }
  .cases { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 12px; font-size: 13px; color: var(--muted); }
  .cases b { color: var(--warn); }
  .verdict { display: flex; flex-direction: column; gap: 4px; }
  p { margin: 0; }
  .main { font-size: 18px; font-weight: 700; line-height: 1.4; }
  .warn { font-size: 14px; font-weight: 700; line-height: 1.4; color: var(--warn); }
  .kept { visibility: hidden; }
  .note { font-size: 14px; color: var(--muted); }
</style>
