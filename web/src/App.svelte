<script lang="ts">
  import TopStrip from './components/TopStrip.svelte';
  import MaterialCard from './components/MaterialCard.svelte';
  import MaterialSummary from './components/MaterialSummary.svelte';
  import ParamsCard from './components/ParamsCard.svelte';
  import SweepCard from './components/SweepCard.svelte';
  import RunCard from './components/RunCard.svelte';
  import ChartPanel from './components/ChartPanel.svelte';
  import ResultsTable from './components/ResultsTable.svelte';
  import PicturesCard from './components/PicturesCard.svelte';
  import CompareCard from './components/CompareCard.svelte';
  import MeshCard from './components/MeshCard.svelte';
  import InverseCard from './components/InverseCard.svelte';
  import FractureCard from './components/FractureCard.svelte';
  import MaterialStep from './material/MaterialStep.svelte';
  import HistoryCard from './components/HistoryCard.svelte';
  import { untrack } from 'svelte';
  import { app } from './lib/store.svelte';
  import { showLang, tr } from './lib/i18n.svelte';
  import { loadSettings, type Theme } from './lib/theme';
  import { isTensile, solved } from './lib/view';

  let theme: Theme = $state('light');
  /** the saved step is known before anything is drawn, so a reload does not flash the other screen */
  let ready = $state(false);
  loadSettings().then((s) => { theme = s.theme; showLang(s.lang); app.step = s.step; ready = true; });
  void app.init();

  /** the simulation material follows Malzeme while it came from there */
  const fitKey = $derived(JSON.stringify(app.fitBody()));
  $effect(() => { void fitKey; untrack(() => app.followMalzeme()); });

  const rows = $derived(app.job && app.job.template === app.templateKey ? app.job.rows : []);
  const overlay = $derived(app.overlay?.template === app.templateKey && (app.overlay?.curves.length ?? 0) > 0);
  const general = $derived(app.error?.field === 'genel' && !app.busy ? tr(app.error.message) : null);
</script>

<div class="shell">
  <TopStrip bind:theme />
</div>
{#if ready}
  <div class="step" style:display={app.step === 'mat' ? null : 'none'}><MaterialStep embedded /></div>
{/if}
<main class="sim" style:display={ready && app.step === 'sim' ? null : 'none'}>
  <div class="body">
    <div class="left">
      {#if app.historyOpen}<HistoryCard />{/if}
      {#if isTensile(app.templateKey)}<MaterialSummary />{:else if app.templateKey !== 'plate'}<MaterialCard />{/if}
      {#if app.templateKey === 'notched'}<CompareCard />{/if}
      <ParamsCard />
      <SweepCard />
      {#if solved(rows).length || overlay}<ChartPanel {rows} />{/if}
      {#if rows.length}<ResultsTable {rows} />{/if}
      {#if app.templateKey !== 'plate'}<FractureCard {rows} />{/if}
      {#if isTensile(app.templateKey) && app.material}<InverseCard />{/if}
      {#if rows.some((r) => (r.mesh?.length ?? 0) > 0)}<MeshCard {rows} />{/if}
      {#if rows.some((r) => Object.keys(r.pictures ?? {}).length)}<PicturesCard {rows} />{/if}
    </div>
    <aside class="right">
      <RunCard {rows} />
      {#if general}<p class="general" role="alert">{general}</p>{/if}
    </aside>
  </div>
</main>

<style>
  .shell { max-width: 1280px; margin: 0 auto; padding: 20px 24px 0; }
  .step :global(main) { padding-top: 16px; }
  main { max-width: 1280px; margin: 0 auto; padding: 16px 24px 20px; display: flex; flex-direction: column; gap: 16px; }
  .body { display: grid; grid-template-columns: minmax(0, 1fr) 300px; gap: 16px; align-items: start; }
  .left, .right { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .right { position: sticky; top: 16px; }
  .general { margin: 0; font-size: 12px; color: var(--bad); }
  @media (max-width: 1099px) { .body { grid-template-columns: minmax(0, 1fr); } .right { position: static; } }
</style>
