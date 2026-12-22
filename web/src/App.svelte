<script lang="ts">
  import TopStrip from './components/TopStrip.svelte';
  import PanelPage from './components/PanelPage.svelte';
  import ParamsCard from './components/ParamsCard.svelte';
  import Silhouette from './components/Silhouette.svelte';
  import SizesPanel from './components/SizesPanel.svelte';
  import SolveBox from './components/SolveBox.svelte';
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
  import type { Place, Stage as StageApi, StageSpecimen } from './stage/stage';
  import type { TemplateKey } from './lib/api';
  import { tick, untrack } from 'svelte';
  import { app } from './lib/store.svelte';
  import { showLang, t, tr } from './lib/i18n.svelte';
  import { loadSettings, type Theme } from './lib/theme';
  import { PAGE_NAMES, type SizesPage } from './lib/mainSizes';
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
  const sizing = $derived(sim && app.view === 'sizes');
  const crack = $derived(app.templateKey !== 'plate' && !!app.job?.fracture && solved(rows).length > 0);
  const inverse = $derived(isTensile(app.templateKey) && !!app.material);
  /** something to see on the result screen */
  const result = $derived(rows.length > 0 || overlay || inverse);

  let stage = $state.raw<StageApi | null>(null);
  let grab = $state<HTMLElement | null>(null);
  let panel = $state<HTMLElement>();
  function onTurn(e: KeyboardEvent) {
    const to = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (!to || e.ctrlKey || e.altKey || e.metaKey) return;
    e.preventDefault();
    stage?.turn(to);
  }

  /** The pressed button is gone after a change of screen: the keyboard goes on from the top of the new one,
   *  and from its row when a page closes. A page takes the focus itself. */
  let was: { view: string; page: string | null } = { view: 'pick', page: null };
  $effect(() => {
    const now = { view: app.view, page: app.page }, before = was;
    was = now;
    if (!sim || now.view === 'pick' || (now.view === before.view && now.page === before.page)) return;
    void tick().then(() => {
      if (panel) panel.scrollTop = 0;
      if (now.page || document.activeElement !== document.body) return;
      const row = now.view === before.view && before.page ? document.querySelector<HTMLElement>(`[data-row=${before.page}]`) : null;
      if (row) row.focus();
      else document.querySelector<HTMLElement>('.sim [data-first]')?.focus({ preventScroll: true });
    });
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

{#snippet sizesPage(page: SizesPage)}
  <PanelPage title={t(PAGE_NAMES[page])}>
    {#if page === 'more'}<ParamsCard />
    {:else if page === 'compare'}<CompareCard />
    {:else if page === 'crack'}<FractureCard {rows} />
    {:else}<SweepCard />{/if}
    {#if app.busy || app.failedHere}<SolveBox />{/if}
  </PanelPage>
{/snippet}
{#snippet generalError()}{#if general}<p class="general err" role="alert">{general}</p>{/if}{/snippet}

<div class="stage" style:display={picking || sizing ? null : 'none'}>
  <Stage {specimens} selected={app.templateKey} mode={app.view} {hover} drag={grab} onlayout={(p) => (places = p)} bind:ok={solid} bind:stage />
</div>
<TopStrip bind:theme />
{#if ready}
  <div class="step" style:display={app.step === 'mat' ? null : 'none'}><MaterialStep /></div>
{/if}
{#if ready && app.step === 'sim' && !app.started}
  {#if app.error}<p class="wait err" role="alert">{tr(app.error.message)}</p>{:else}<p class="wait" role="status">{t('Yükleniyor…')}</p>{/if}
{/if}
{#if picking}<PickScreen {specimens} {places} {solid} onhover={(key) => (hover = key)} />{/if}
<main class="sim" style:display={sim && !picking ? null : 'none'}>
  {#if app.view === 'sizes'}
    {#if solid}
      <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
      <div class="beside grab" bind:this={grab} tabindex="0" role="group" aria-label={t('Numuneyi çevir: sürükle ya da sol ve sağ ok tuşlarını kullan')} onkeydown={onTurn}></div>
    {:else}
      <div class="beside drawn"><Silhouette key={app.templateKey} params={app.sizesOf(app.templateKey)} /></div>
    {/if}
    {#if app.historyOpen}<div class="beside history"><HistoryCard /></div>{/if}
    <div class="panel" bind:this={panel}>
      <div class="inner">
        {#if app.page}{@render sizesPage(app.page as SizesPage)}{:else}<SizesPanel {result} />{/if}
        {@render generalError()}
      </div>
    </div>
  {/if}
  <!-- stays mounted, so a report on its way is not lost; its charts are drawn when it is on screen -->
  <div class="result" style:display={app.view === 'result' ? null : 'none'}>
    <div class="here">
      {#if app.view === 'result'}
        <button class="word" data-first onclick={() => app.show('sizes')}>‹ {t('Ölçülere dön')}</button>
        <h2>{t(TEMPLATE_NAMES[app.templateKey])}</h2>
        <button class="word" onclick={() => app.show('pick')}>‹ {t('Numune seç')}</button>
      {/if}
    </div>
    <div class="body">
      <div class="left">
        {#if app.view === 'result'}
          {#if app.historyOpen}<HistoryCard />{/if}
          {#if solved(rows).length || overlay}<ChartPanel {rows} />{/if}
          {#if rows.length}<ResultsTable {rows} />{/if}
          {#if crack}<section class="card pad"><h2>{t('Çatlak başlangıcı')}</h2><FractureCard {rows} settings={false} /></section>{/if}
          {#if inverse}<InverseCard />{/if}
          {#if rows.some((r) => (r.mesh?.length ?? 0) > 0)}<MeshCard {rows} />{/if}
          {#if rows.some((r) => Object.keys(r.pictures ?? {}).length)}<PicturesCard {rows} />{/if}
        {/if}
      </div>
      <div class="right">
        <section class="card pad">
          <h2>{t('Çözüm')}</h2>
          {#if app.view === 'result'}<SolveBox />{/if}
          <RunCard {rows} />
        </section>
        {#if app.view === 'result'}{@render generalError()}{/if}
      </div>
    </div>
  </div>
</main>

<style>
  .stage { position: fixed; inset: 0; }
  .step :global(main) { padding-top: 8px; }
  .wait { margin: 0; padding: 24px var(--edge); font-size: 18px; color: var(--muted); }
  .wait.err { color: var(--bad); }

  /* sizes: the specimen on the left, the panel on the right on its own ground; each keeps its place */
  .sim { --panel: calc(min(37vw, 430px) + var(--edge) + 24px); }
  .beside { position: fixed; inset: var(--bar) var(--panel) 0 0; }
  .grab { cursor: grab; border-radius: 14px; }
  .grab:active { cursor: grabbing; }
  .grab:focus-visible { outline-offset: -6px; }
  .drawn { padding: 5vh 8%; color: var(--muted); }
  .history { padding: 8px 0 20px var(--edge); overflow-y: auto; }
  .panel { position: fixed; inset: var(--bar) 0 0 auto; width: var(--panel); display: flex; padding: 0 var(--edge) 0 24px; overflow-y: auto; background: var(--bg);
    transition: background-color 150ms; }
  .inner { width: 100%; min-width: 0; margin: auto 0; padding: 4px 0 24px; }
  /* boxes and buttons of the pages stand on the ground, not on a card */
  .panel :global(:is(.page input:not([type='range']), .page select)) { background: var(--card); border-color: var(--muted); }
  .panel :global(.page input:focus), .panel :global(.page select:focus) { outline: 3px solid var(--ink); outline-offset: 0; border-color: var(--ink); box-shadow: none; }
  @media (max-width: 999px) {
    .beside { inset: var(--bar) 0 50%; }
    .drawn { padding: 12px 8%; }
    .history { padding: 8px var(--edge); }
    .panel { inset: 50% 0 0; width: auto; padding: 0 var(--edge); }
    .inner { max-width: 620px; margin: 0 auto; }
  }

  .here { display: flex; align-items: baseline; gap: 20px; }
  .here button { font-size: 15px; }
  .here button:last-child { margin-left: auto; }
  .here h2 { margin: 0; font-size: 26px; font-weight: 800; letter-spacing: -0.03em; }
  .result { max-width: 1280px; margin: 0 auto; padding: 0 24px 20px; display: flex; flex-direction: column; gap: 16px; }
  .body { display: grid; grid-template-columns: minmax(0, 1fr) 300px; gap: 16px; align-items: start; }
  .left, .right { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .right { position: sticky; top: calc(var(--bar) + 8px); }
  .pad { padding: 16px 18px; display: flex; flex-direction: column; gap: 10px; }
  .pad h2 { margin: 0; font-size: 15px; }
  .general { margin: 8px 0 0; font-size: 13px; color: var(--bad); }
  @media (max-width: 1099px) { .body { grid-template-columns: minmax(0, 1fr); } .right { position: static; } }
</style>
