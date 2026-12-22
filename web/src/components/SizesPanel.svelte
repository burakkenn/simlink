<script lang="ts">
  /** "Ölçüler": the main sizes, a row for everything else, and Çöz. The specimen beside it follows every change. */
  import MaterialSummary from './MaterialSummary.svelte';
  import RowLink from './RowLink.svelte';
  import SizeSlider from './SizeSlider.svelte';
  import SolveBox from './SolveBox.svelte';
  import { app } from '../lib/store.svelte';
  import { t, tr } from '../lib/i18n.svelte';
  import { invalidSize, mainSizes, PAGE_NAMES, rowError, rowsOf, rowState } from '../lib/mainSizes';
  import { inverseText, RESULT_NAMES } from '../lib/resultRows';
  import { isTensile, paramBadge, TEMPLATE_NAMES } from '../lib/view';

  const key = $derived(app.templateKey);
  const bad = $derived(invalidSize(app));
</script>

<div class="sizes">
  <div class="nav">
    <button class="word" data-first onclick={() => app.show('pick')}>‹ {t('Numune seç')}</button>
    {#if app.offersResult}<button class="word" onclick={() => app.show('result')}>{t('Sonuç')} ›</button>{/if}
  </div>
  <div class="title">
    <h2 tabindex="-1">{t(TEMPLATE_NAMES[key])}</h2>
    {#if isTensile(key)}
      <div class="shape" role="group" aria-label={t('Model şekli')}>
        <button class="word" class:on={app.modelShape === 'round'} aria-pressed={app.modelShape === 'round'} onclick={() => app.setModelShape('round')}>{t('Yuvarlak')}</button>
        <button class="word" class:on={app.modelShape === 'flat'} aria-pressed={app.modelShape === 'flat'} onclick={() => app.setModelShape('flat')}>{t('Yassı')}</button>
      </div>
    {/if}
  </div>
  {#if key !== 'plate'}<MaterialSummary />{/if}

  {#if app.template}
    <div class="main">
      {#each mainSizes(app.template) as p (`${key} ${p.name}`)}
        <SizeSlider spec={p} value={app.base[p.name] ?? p.default} badge={paramBadge(app.origins[key]?.[p.name], app.missing[key]?.[p.name])}
          error={bad && !bad.page && bad.name === p.name ? tr(bad.reason) : null} swept={app.sweep[p.name]?.[2] ?? null}
          onchange={(v) => app.setParam(p.name, v)} onsweep={() => app.openPage('sweep')} />
      {/each}
    </div>
    <div class="rows">
      {#each rowsOf(key) as page (page)}
        <RowLink {page} name={t(PAGE_NAMES[page])} state={rowState(page, app)} bad={rowError(page, app) !== null} onclick={() => app.openPage(page)} />
      {/each}
      {#if isTensile(key) && app.material && !app.offersResult}
        <!-- it belongs to the result, but a running or finished one must stay in reach without it -->
        {@const s = inverseText(app)}
        <RowLink page="inverse" name={t(RESULT_NAMES.inverse)} state={s.text} bad={s.bad} onclick={() => app.openPage('inverse')} />
      {/if}
    </div>
  {/if}
  <SolveBox start />
</div>

<style>
  .sizes { display: flex; flex-direction: column; gap: 10px; }
  .nav { display: flex; justify-content: space-between; margin-bottom: -8px; }
  .nav button { font-size: 16px; }
  .title { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0 20px; }
  h2 { margin: 0; font-size: 34px; font-weight: 800; letter-spacing: -0.035em; line-height: 1.1; }
  .shape { display: flex; gap: 20px; }
  .shape button { font-size: 16px; }
  .main { display: flex; flex-direction: column; gap: 6px; }
</style>
