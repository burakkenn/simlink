<script lang="ts">
  /** "Malzeme": the curve on the left, on the right what came out of it and a row for everything else. */
  import { tick } from 'svelte';
  import PanelPage from '../components/PanelPage.svelte';
  import RowLink from '../components/RowLink.svelte';
  import AnsysBox from './components/AnsysBox.svelte';
  import ChartPanel from './components/ChartPanel.svelte';
  import DropZone from './components/DropZone.svelte';
  import FilePage from './components/FilePage.svelte';
  import GoBox from './components/GoBox.svelte';
  import Messages from './components/Messages.svelte';
  import RangePage from './components/RangePage.svelte';
  import Results from './components/Results.svelte';
  import Specimens from './components/Specimens.svelte';
  import TableChart from './components/TableChart.svelte';
  import TableValues from './components/TableValues.svelte';
  import TopStrip from './components/TopStrip.svelte';
  import { app as sim } from '../lib/store.svelte';
  import { t } from '../lib/i18n.svelte';
  import { MAT_NAMES, matPages, matRow, type MatPage } from './lib/pages';
  import { material as app } from './lib/store.svelte';

  // reopens the work that was open before the page was reloaded; the simulation follows it by itself
  void app.restore();

  let page = $state<MatPage | null>(null);
  const rows = $derived(matPages(app));
  /** a loaded table has fewer rows than a test */
  const shown = $derived(app.hasWork && page && rows.includes(page) ? page : null);
  /** a new answer is on its way: what the old one said is dimmed, the boxes and buttons in use are not */
  const waiting = $derived((app.pending || app.busy) && !!app.file && !!app.result);
  let root: HTMLElement;
  let pane = $state<HTMLElement>();
  let zone: DropZone;

  function open(p: MatPage) {
    page = p;
    if (pane) pane.scrollTop = 0;
  }
  /** the keyboard goes on from the row of the closed page */
  async function close() {
    const was = page;
    page = null;
    await tick();
    if (pane) pane.scrollTop = 0;
    pane?.querySelector<HTMLElement>(`[data-row=${was}]`)?.focus();
  }

  /** The pressed button is gone when a material opens or closes: the keyboard goes on from the heading of what came. */
  let had: boolean | null = null;
  $effect(() => {
    const has = app.hasWork, before = had;
    had = has;
    if (!has) page = null;
    if (before === null || before === has || app.restored || sim.step !== 'mat') return;
    void tick().then(() => { if (document.activeElement === document.body) root.querySelector<HTMLElement>('h2[tabindex]')?.focus({ preventScroll: true }); });
  });

  /** Escape goes one step back, as in Simülasyon, unless a box or a handle in the hand has its own use for it. */
  function onEscape(e: KeyboardEvent) {
    if (e.key !== 'Escape' || e.repeat || e.isComposing || !shown || sim.step !== 'mat') return;
    if (e.target instanceof Element && e.target.closest('input, select, textarea')) return;
    if (root.querySelector('.handle.held')) return;
    void close();
  }
</script>

<svelte:window onkeydowncapture={onEscape} />

<main bind:this={root}>
  {#if app.hasWork}
    <div class="left">
      {#if app.table}<TableChart />{:else}<ChartPanel />{/if}
    </div>
    <div class="pane" class:waiting bind:this={pane}>
      <div class="inner" data-menu>
        {#if shown}
          <PanelPage title={t(MAT_NAMES[shown])} back={t('Malzemeye dön')} onclose={close}>
            {#if shown === 'file'}<FilePage />
            {:else if shown === 'range'}<RangePage />
            {:else if shown === 'samples'}<Specimens onadd={() => zone.add()} />
            {:else if shown === 'workbench'}<AnsysBox />
            {:else}<Results all />{/if}
            <Messages page={shown} />
          </PanelPage>
        {:else}
          <div class="overview">
            <TopStrip />
            <Messages />
            {#if app.table}<TableValues />{:else}<Results />{/if}
            <div class="rows">
              {#each rows as p (p)}
                {@const s = matRow(p, app)}
                <RowLink page={p} name={t(MAT_NAMES[p])} state={s.text} bad={s.bad} onclick={() => open(p)} />
              {/each}
            </div>
            <GoBox />
          </div>
        {/if}
      </div>
    </div>
  {/if}
  <DropZone bind:this={zone} onfile={() => (page = null)} />
</main>

<style>
  /* the places of Simülasyon's stage and panel (App.svelte), so nothing jumps between the two steps */
  .left { position: fixed; inset: var(--bar) var(--panel) 0 0; padding: 12px 12px 16px calc(var(--edge) - 14px); }
  .pane { position: fixed; inset: var(--bar) 0 var(--dock, 0px) auto; width: var(--panel); display: flex; padding: 0 var(--edge) 0 24px; overflow-y: auto; background: var(--bg); transition: background-color 150ms; }
  .inner { width: 100%; min-width: 0; margin: auto 0; padding: 4px 0 16px; }
  .overview { display: flex; flex-direction: column; gap: 10px; }
  .rows { border-top: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); }
  .rows :global(.row-link) { min-height: 42px; }
  .pane :global(:is(.results, .ansys, .pick small, .measured, .messages .notes)) { transition: opacity 150ms; }
  .pane.waiting :global(:is(.results, .ansys, .pick small, .measured, .messages .notes)) { opacity: 0.55; }
  .pane.waiting :global(.results.stale :is(.row, .r2)) { opacity: 1; } /* outdated as well: dimmed once, not twice */
  /* boxes and buttons of the pages stand on the ground, not on a card */
  .pane :global(:is(.page input:not([type='checkbox']), .page select)) { background: var(--card); border-color: var(--muted); }
  .pane :global(input) { font-family: var(--font-ui); font-variant-numeric: tabular-nums; }
  .pane :global(:is(.page .bad input, .page .bad select)) { border-color: var(--bad); }
  .pane :global(:is(.page input:not([type='checkbox']), .page select):focus) { outline: 3px solid var(--ink); outline-offset: 0; border-color: var(--ink); box-shadow: none; }
  @media (max-width: 999px) {
    .left { inset: var(--bar) 0 50%; padding: 4px var(--edge) 0 calc(var(--edge) - 14px); }
    .pane { inset: 50% 0 var(--dock, 0px); width: auto; padding: 0 var(--edge); }
    .inner { max-width: 620px; margin: 0 auto; }
  }
</style>
