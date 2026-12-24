<script lang="ts">
  /** The way on: the simulation with this material. Under it, the way back to the empty screen. */
  import { symInHtml } from '../../lib/sym';
  import { tip } from '../../lib/tip';
  import { t, tr } from '../../lib/i18n.svelte';
  import { app as sim } from '../../lib/store.svelte';
  import { TEST } from '../../part/material';
  import { part } from '../../part/store.svelte';
  import { material as app } from '../lib/store.svelte';

  const off = $derived(app.table ? app.tableE === null : !app.result || app.stale);
  const why = $derived(app.table ? t('E değerini gir.') : t('Önce bir test yükle ve sonucu gör.'));
  let going = $state(false);
  /** the simulation takes what this step shows, then the first screen of Kendi parçan opens; the ready specimens have the material too */
  async function goSimulate() {
    going = true;
    const ok = await sim.useFitMaterial();
    going = false;
    if (!ok) return; // the reason is shown on this step
    if (!part.many) part.choose(TEST, sim.material); // the bodies of an assembly keep their own
    part.go('pick');
    part.setBay('own');
    sim.fromMalzeme();
  }

  /** the end of the panel is out of sight: rows go on behind the button */
  let end = $state<HTMLElement>();
  let more = $state(false);
  $effect(() => {
    if (!end) return;
    const seen = new IntersectionObserver(([e]) => { more = !e.isIntersecting; }, { root: end.closest('.pane'), rootMargin: '0px 0px 20px' });
    seen.observe(end);
    return () => seen.disconnect();
  });
</script>

<div class="go" class:more>
  {#if app.table && off}<p class="lock">{why}</p>{/if}
  {#if sim.buttonError}<p class="err" role="alert">{@html symInHtml(tr(sim.buttonError))}</p>{/if}
  <button class="primary" disabled={off || going} onclick={goSimulate} use:tip={off ? why : undefined}>{t('Bu malzemeyle simülasyona geç')}</button>
  <button class="link" onclick={() => app.reset()}>{t('Boş hâle dön')}</button>
</div>
<div class="end" bind:this={end}></div>

<style>
  .go { display: flex; flex-direction: column; gap: 6px; }
  .primary { min-height: 52px; border-radius: 14px; font-size: 16px; }
  .link { align-self: center; }
  p { margin: 0; font-size: 14px; }
  .lock { color: var(--warn); }
  .err { color: var(--bad); }
  /* the button stays in sight when warnings make the panel longer than the window */
  @media (min-width: 1000px) { .go { position: sticky; bottom: 0; padding: 6px 0 4px; background: var(--bg); transition: background-color 150ms; }
    .more::before { content: ''; position: absolute; left: 0; right: 0; bottom: 100%; height: 44px; pointer-events: none;
      background: linear-gradient(to top, var(--bg) 8%, transparent); }
  }
  .end { height: 1px; margin-top: -1px; }
</style>
