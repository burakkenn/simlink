<script lang="ts">
  import TopStrip from './components/TopStrip.svelte';
  import PanelPage from './components/PanelPage.svelte';
  import ParamsCard from './components/ParamsCard.svelte';
  import Silhouette from './components/Silhouette.svelte';
  import SizesPanel from './components/SizesPanel.svelte';
  import SolveBox from './components/SolveBox.svelte';
  import SweepCard from './components/SweepCard.svelte';
  import ResultPanel from './components/ResultPanel.svelte';
  import KindSwitch from './components/KindSwitch.svelte';
  import ResultsTable from './components/ResultsTable.svelte';
  import PicturesCard from './components/PicturesCard.svelte';
  import CompareCard from './components/CompareCard.svelte';
  import CasePicker from './components/CasePicker.svelte';
  import MeshCard from './components/MeshCard.svelte';
  import InverseCard from './components/InverseCard.svelte';
  import FractureCard from './components/FractureCard.svelte';
  import MaterialStep from './material/MaterialStep.svelte';
  import HistoryCard from './components/HistoryCard.svelte';
  import PickScreen from './components/PickScreen.svelte';
  import Bays from './part/Bays.svelte';
  import PartScreen from './part/PartScreen.svelte';
  import Side from './part/Side.svelte';
  import { part } from './part/store.svelte';
  import HelperPanel from './helper/HelperPanel.svelte';
  import Stage from './stage/Stage.svelte';
  import type { Place, Stage as StageApi, StageSpecimen } from './stage/stage';
  import type { TemplateKey } from './lib/api';
  import { tick, untrack } from 'svelte';
  import { app } from './lib/store.svelte';
  import { showLang, t, tr } from './lib/i18n.svelte';
  import { loadSettings, type Theme } from './lib/theme';
  import { PAGE_NAMES, type SizesPage } from './lib/mainSizes';
  import { RESULT_NAMES, type ResultPage } from './lib/resultRows';
  import { sceneGap, stageLoad } from './lib/curve';
  import { solved } from './lib/view';

  let theme: Theme = $state('light');
  /** the saved step is known before anything is drawn, so a reload does not flash the other screen */
  let ready = $state(false);
  loadSettings().then((s) => { theme = s.theme; showLang(s.lang); app.step = s.step; void part.init(s.bay); ready = true; });
  void app.init();

  /** the simulation material always follows Malzeme */
  const fitSignal = $derived(app.fitSignal);
  $effect(() => { void fitSignal; untrack(() => app.followMalzeme()); });

  const general = $derived(app.error?.field === 'genel' && !app.busy ? tr(app.error.message) : null);

  /** the case on the result screen */
  const shown = $derived(app.view === 'result' ? app.look.row : null);
  /** one stage for all screens, so the specimens keep their place and movement; a result stands in its own sizes */
  const specimens = $derived<StageSpecimen[]>(app.templates.length
    ? (['plate', app.tensileKey, 'notched'] as const).map((key) => ({ key, params: { ...app.sizesOf(key), ...(key === app.templateKey ? shown?.params : null) } })) : []);
  let places = $state.raw<Place[]>([]);
  let hover = $state<TemplateKey | null>(null);
  let solid = $state(true);
  const simStep = $derived(ready && app.started && part.started && app.step === 'sim');
  /** the ready specimens; the other side is Kendi parçan, with screens of its own */
  const sim = $derived(simStep && part.bay === 'ready');
  const picking = $derived(sim && app.view === 'pick');
  const beside = $derived(sim && !picking);

  /** The 3D file of the case on screen: asked for when the case, its mesh or the run changes. */
  const wanted = $derived(sim && shown && solid ? app.look.sceneKey : '');
  $effect(() => { void wanted; if (sim && app.view === 'result' && solid) untrack(() => void app.look.load()); });
  const pictured = $derived(!!shown && Object.keys(shown.pictures ?? {}).length > 0);
  /** why a solved case has no 3D on screen; null: it has, or it is on its way */
  const why = $derived.by(() => {
    if (!shown || !solved([shown]).length) return null;
    const state = app.look.sceneState;
    if (!solid) return pictured ? t('3D görüntü bu ekranda çizilemiyor; ANSYS görüntüsü gösteriliyor.') : t('3D görüntü bu ekranda çizilemiyor; bu durumun ANSYS görüntüsü de yok.');
    if (state === 'failed') return pictured ? t('3D sonuç açılamadı; ANSYS görüntüsü gösteriliyor.') : t('3D sonuç açılamadı; bu durumun ANSYS görüntüsü de yok.');
    if (state === 'none') return pictured ? t('Bu durumun 3D sonucu yok; ANSYS görüntüsü gösteriliyor.') : t('Bu durumun 3D sonucu ve ANSYS görüntüsü yok; numune renksiz gösteriliyor.');
    return null;
  });
  /** the ANSYS picture stands in for the 3D */
  const instead = $derived(!!why && pictured);
  const scene = $derived(shown ? app.look.scene : null);
  const gap = $derived(shown && scene ? sceneGap(shown, app.templateKey, app.look.pos, scene) : null);
  const load = $derived(shown ? stageLoad(shown, app.templateKey, app.look.pos, scene) : Infinity);
  let zoom = $state(1);
  const onResult = $derived(!!shown);
  $effect(() => { void app.templateKey; void onResult; zoom = 1; }); // a result is first seen whole; the wheel brings it nearer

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
      if (now.page || app.historyOpen || document.activeElement !== document.body) return;
      const row = now.view === before.view && before.page ? document.querySelector<HTMLElement>(`.sim [data-row=${before.page}]`) : null;
      if (row) row.focus();
      else document.querySelector<HTMLElement>('.sim [data-first]')?.focus({ preventScroll: true });
    });
  });

  /** Escape goes one step back, unless a box, a dialog or a menu has its own use for it.
   *  Listens first (capture): a dialog that closes on the same key press is still open here. */
  function onEscape(e: KeyboardEvent) {
    if (e.key !== 'Escape' || e.repeat || e.isComposing || !simStep) return;
    if (e.target instanceof Element && e.target.closest('input, select, textarea, [contenteditable]')) return;
    if (document.querySelector('[role=dialog], dialog[open], [role=menu]')) return;
    if (app.historyOpen) closeHistory();
    else if (part.bay === 'own') part.back();
    else app.back();
  }

  function closeHistory() {
    app.closeHistory();
    document.querySelector<HTMLElement>('header.bar .hist')?.focus();
  }
</script>

<svelte:window onkeydowncapture={onEscape} onpagehide={() => app.saveTyped()} />

{#snippet sizesPage(page: SizesPage)}
  <PanelPage title={t(PAGE_NAMES[page])}>
    {#if page === 'more'}<ParamsCard />
    {:else if page === 'compare'}<CompareCard />
    {:else if page === 'crack'}<FractureCard rows={app.rows} />
    {:else}<SweepCard />{/if}
    {#if app.busy || app.failedHere}<SolveBox />{/if}
  </PanelPage>
{/snippet}
{#snippet resultPage(page: ResultPage)}
  <PanelPage title={t(RESULT_NAMES[page])}>
    <SolveBox />
    {#if page === 'inverse'}<InverseCard />
    {:else if page === 'mesh'}<MeshCard rows={app.rows} />
    {:else if page === 'crack'}<FractureCard rows={app.rows} settings={false} />
    {:else}<CasePicker /><ResultsTable rows={app.rows} />{/if}
  </PanelPage>
{/snippet}
{#snippet generalError()}{#if general}<p class="general err" role="alert">{general}</p>{/if}{/snippet}

<div class="stage" style:display={simStep && !instead ? null : 'none'}><Side on={part.bay === 'ready'} from="right">
  <Stage {specimens} selected={app.templateKey} mode={app.view} {scene} kind={app.look.kind} {load} cut={!!shown && app.look.cut} bind:zoom {hover} drag={grab} onlayout={(p) => (places = p)} bind:ok={solid} bind:stage />
</Side></div>
<div style:display={simStep ? null : 'none'}><PartScreen on={simStep && part.bay === 'own'} /></div>
<TopStrip bind:theme />
{#if ready && app.historyOpen}<HistoryCard onclose={closeHistory} />{/if}
{#if ready && !app.historyOpen}<HelperPanel />{/if}
{#if ready}
  <div class="step" style:display={app.step === 'mat' ? null : 'none'}><MaterialStep /></div>
{/if}
{#if ready && app.step === 'sim' && !simStep}
  {#if app.error}<p class="wait err" role="alert">{tr(app.error.message)}</p>{:else}<p class="wait" role="status">{t('Yükleniyor…')}</p>{/if}
{/if}
{#if picking}<Bays /><PickScreen {specimens} {places} {solid} onhover={(key) => (hover = key)} />{/if}
<main class="sim" style:display={sim && !picking ? null : 'none'}>
  {#if beside}
    {#if instead}
      <div class="beside picture"><PicturesCard /></div>
    {:else if solid}
      <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
      <div class="beside grab" bind:this={grab} tabindex="0" role="group" aria-label={t('Numuneyi çevir: sürükle ya da sol ve sağ ok tuşlarını kullan')} onkeydown={onTurn}></div>
    {:else}
      <div class="beside drawn"><Silhouette key={app.templateKey} params={shown?.params ?? app.sizesOf(app.templateKey)} /></div>
    {/if}
    {#if shown && solved([shown]).length}<div class="on-stage"><KindSwitch note={why} {gap} /></div>{/if}
    <div class="panel" bind:this={panel}>
      <div class="inner" data-menu>
        {#if app.page && (app.view === 'result' || app.page === 'inverse')}{@render resultPage(app.page as ResultPage)}
        {:else if app.page}{@render sizesPage(app.page as SizesPage)}
        {:else if app.view === 'result'}<ResultPanel scale={!!scene && !instead} loading={solid && app.look.sceneState === 'loading'} />
        {:else}<SizesPanel />{/if}
        {@render generalError()}
      </div>
    </div>
  {/if}
</main>

<style>
  .stage { position: fixed; inset: 0; }
  .wait { margin: 0; padding: 24px var(--edge); font-size: 18px; color: var(--muted); }
  .wait.err { color: var(--bad); }

  /* sizes and result: the specimen on the left, the panel on the right on its own ground; each keeps its place */
  .beside { position: fixed; inset: var(--bar) var(--panel) 0 0; }
  .grab { cursor: grab; border-radius: 14px; }
  .grab:active { cursor: grabbing; }
  .grab:focus-visible { outline-offset: -6px; }
  .drawn { padding: 5vh 8%; color: var(--muted); }
  .picture { display: flex; flex-direction: column; justify-content: center; align-items: center; gap: 8px; padding: 12px 12px 108px var(--edge); }
  .on-stage { position: fixed; left: calc(var(--edge) - 14px); bottom: 20px; max-width: calc(100% - var(--panel) - var(--edge)); }
  .panel { position: fixed; inset: var(--bar) 0 var(--dock, 0px) auto; width: var(--panel); display: flex; padding: 0 var(--edge) 0 24px; overflow-y: auto; background: var(--bg);
    transition: background-color 150ms; }
  /* it starts at the top, so its heading stands still from screen to screen; the screen fills the panel, so Çöz can stand at the bottom */
  .inner { display: flex; flex-direction: column; width: 100%; min-width: 0; min-height: 100%; padding: clamp(6px, 3vh, 32px) 0 0; }
  .inner > :global(*) { flex: 1 0 auto; }
  .inner:not(:has(:global(.solve-foot))) { padding-bottom: 16px; }
  /* boxes and buttons of the pages stand on the ground, not on a card */
  .panel :global(:is(.page input:not([type='range']), .page select)) { background: var(--card); border-color: var(--muted); }
  .panel :global(.page input:focus), .panel :global(.page select:focus) { outline: 3px solid var(--ink); outline-offset: 0; border-color: var(--ink); box-shadow: none; }
  @media (max-width: 999px) {
    .beside { inset: var(--bar) 0 50%; }
    .drawn { padding: 12px 8%; }
    .picture { padding: 8px var(--edge) 88px; }
    .on-stage { bottom: 50%; max-width: calc(100% - var(--edge)); }
    .panel { inset: 50% 0 var(--dock, 0px); width: auto; padding: 0 var(--edge); }
    .inner { max-width: 620px; margin: 0 auto; }
  }

  .general { margin: 8px 0 0; font-size: 13px; color: var(--bad); }
</style>
