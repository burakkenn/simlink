<script lang="ts">
  import TopStrip from './components/TopStrip.svelte';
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
  import PickScreen from './components/PickScreen.svelte';
  import Stage from './stage/Stage.svelte';
  import type { Place, StageSpecimen } from './stage/stage';
  import type { TemplateKey } from './lib/api';
  import { tick, untrack } from 'svelte';
  import { app } from './lib/store.svelte';
  import { showLang, t, tr } from './lib/i18n.svelte';
  import { loadSettings, type Theme } from './lib/theme';
  import { isTensile, solved, TEMPLATE_NAMES } from './lib/view';

  let theme: Theme = $state('light');
  /** the saved step is known before anything is drawn, so a reload does not flash the other screen */
  let ready = $state(false);
  loadSettings().then((s) => { theme = s.theme; showLang(s.lang); app.step = s.step; ready = true; });
  void app.init();

  /** the simulation material always follows Malzeme */
  const fitSignal = $derived(app.fitSignal);
  $effect(() => { void fitSignal; untrack(() => app.followMalzeme()); });

  const rows = $derived(app.job && app.job.template === app.templateKey ? app.job.rows : []);
  const overlay = $derived(app.overlay?.template === app.templateKey && (app.overlay?.curves.length ?? 0) > 0);
  const general = $derived(app.error?.field === 'genel' && !app.busy ? tr(app.error.message) : null);

  /** one stage for all screens, so the specimens keep their place and movement */
  const specimens = $derived<StageSpecimen[]>(app.templates.length
    ? (['plate', app.tensileKey, 'notched'] as const).map((key) => ({ key, params: app.sizesOf(key) })) : []);
  let places = $state.raw<Place[]>([]);
  let hover = $state<TemplateKey | null>(null);
  let solid = $state(true);
  const sim = $derived(ready && app.started && app.step === 'sim');
  const picking = $derived(sim && app.view === 'pick');

  let toPick = $state<HTMLButtonElement>();
  let wasPicking = false;
  $effect(() => { // the pressed button is gone: the keyboard goes on from the top of the new screen
    if (wasPicking && sim && !picking) void tick().then(() => { if (document.activeElement === document.body) toPick?.focus({ preventScroll: true }); });
    wasPicking = picking;
  });

  /** Escape goes one step back, unless a box, a dialog or a menu has its own use for it.
   *  Listens first (capture): a dialog that closes on the same key press is still open here. */
  function onEscape(e: KeyboardEvent) {
    if (e.key !== 'Escape' || e.repeat || e.isComposing || !sim) return;
    if (e.target instanceof Element && e.target.closest('input, select, textarea, [contenteditable]')) return;
    if (document.querySelector('[role=dialog], dialog[open], [role=menu]')) return;
    app.back();
  }
</script>

<svelte:window onkeydowncapture={onEscape} />

<div class="stage" style:display={picking ? null : 'none'}>
  <Stage {specimens} selected={app.templateKey} mode={app.view} {hover} onlayout={(p) => (places = p)} bind:ok={solid} />
</div>
<TopStrip bind:theme />
{#if ready}
  <div class="step" style:display={app.step === 'mat' ? null : 'none'}><MaterialStep /></div>
{/if}
{#if picking}<PickScreen {specimens} {places} {solid} onhover={(key) => (hover = key)} />{/if}
<main class="sim" style:display={sim && !picking ? null : 'none'}>
  <div class="here">
    <button class="word" bind:this={toPick} onclick={() => app.show('pick')}>‹ {t('Numune seç')}</button>
    <h2>{t(TEMPLATE_NAMES[app.templateKey])}</h2>
  </div>
  <div class="body">
    <div class="left">
      {#if app.historyOpen}<HistoryCard />{/if}
      {#if app.templateKey !== 'plate'}<MaterialSummary />{/if}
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
  .stage { position: fixed; inset: 0; }
  .step :global(main) { padding-top: 8px; }
  .here { display: flex; align-items: baseline; gap: 20px; }
  .here button { font-size: 15px; }
  h2 { margin: 0; font-size: 26px; font-weight: 800; letter-spacing: -0.03em; }
  main { max-width: 1280px; margin: 0 auto; padding: 0 24px 20px; display: flex; flex-direction: column; gap: 16px; }
  .body { display: grid; grid-template-columns: minmax(0, 1fr) 300px; gap: 16px; align-items: start; }
  .left, .right { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .right { position: sticky; top: calc(var(--bar) + 8px); }
  .general { margin: 0; font-size: 12px; color: var(--bad); }
  @media (max-width: 1099px) { .body { grid-template-columns: minmax(0, 1fr); } .right { position: static; } }
</style>
