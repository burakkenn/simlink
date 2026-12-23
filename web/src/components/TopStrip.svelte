<script lang="ts">
  import ThemeToggle from './ThemeToggle.svelte';
  import LangToggle from './LangToggle.svelte';
  import { app } from '../lib/store.svelte';
  import { t } from '../lib/i18n.svelte';
  import { jobText } from '../lib/view';
  import { part } from '../part/store.svelte';
  import { partFailed, partJobText } from '../part/words';
  import type { Theme } from '../lib/theme';

  let { theme = $bindable('light') }: { theme: Theme } = $props();
  /** one solve at a time: the one that runs is told on both sides */
  const own = $derived(part.busy || (part.bay === 'own' && !app.busy));
  const busy = $derived(app.busy || part.busy);
  const bad = $derived(own ? part.about?.state === 'hata' || !!partFailed(part.about) : app.job?.state === 'hata');

  /** From Malzeme back to where Simülasyon was; pressed there, to the specimens. */
  function openSim() {
    if (app.step === 'mat') app.setStep('sim');
    else if (part.bay === 'own') part.go('pick');
    else app.show('pick');
    app.closeHistory();
  }
  /** The runs belong to Simülasyon: from Malzeme the button goes there first. */
  function onHistory() {
    if (app.historyOpen) { app.closeHistory(); return; }
    app.setStep('sim');
    void app.openHistory();
  }
</script>

<header class="bar" class:over={app.historyOpen}>
  <h1>SimLink</h1>
  <div class="steps" role="group" aria-label={t('Adım')}>
    <button class="word" class:on={app.step === 'mat'} aria-pressed={app.step === 'mat'} onclick={() => app.setStep('mat')}>{t('Malzeme')}</button>
    <button class="word" class:on={app.step === 'sim'} aria-pressed={app.step === 'sim'} onclick={openSim}>{t('Simülasyon')}</button>
  </div>
  {#if app.step === 'sim'}
    <span class="status" class:busy class:bad aria-live="polite">
      <span class="dot"></span><span class="say">{own ? partJobText(part.about) : jobText(app.job, app.templateKey)}</span>
    </span>
  {/if}
  <button class="word hist" class:on={app.historyOpen} aria-expanded={app.historyOpen} onclick={onHistory}>{t('Geçmiş')}</button>
  <LangToggle />
  <ThemeToggle bind:theme />
</header>

<style>
  /* its own ground: a specimen seen from close up passes under it */
  header { position: sticky; top: 0; z-index: 8; display: flex; flex-wrap: wrap; align-items: center; align-content: center; gap: 0 30px;
    height: var(--bar); padding: 0 var(--edge); background: var(--bg); transition: background-color 150ms; }
  /* the shadow of the drawer goes on through the bar, under its words */
  .over::before { content: ''; position: absolute; z-index: -1; inset: 0 0 auto auto; width: var(--drawer); height: 100vh; clip-path: inset(0 0 calc(100% - var(--bar)) -90px);
    background: var(--bg); box-shadow: var(--shadow-drawer); pointer-events: none; animation: drawer-in 260ms var(--ease-out); transition: background-color 150ms; }
  h1 { margin: 0 8px 0 0; font-size: 26px; font-weight: 800; letter-spacing: -0.03em; }
  .steps { display: flex; gap: 30px; }
  .hist { margin-left: auto; }
  .status { display: inline-flex; align-items: center; gap: 8px; font-size: 14px; color: var(--muted); }
  .say { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  /* it ends where the drawer begins; 390px: what stands before it */
  @media (min-width: 1100px) { .over .status { max-width: calc(100vw - var(--drawer) - var(--edge) - 390px); } }
  .dot { flex: none; width: 8px; height: 8px; border-radius: 50%; background: var(--off); }
  .busy { color: var(--ink); }
  .busy .dot { background: var(--accent); animation: pulse 1s ease-in-out infinite; }
  .bad .dot { background: var(--bad); }
  @media (max-width: 1099px) { .status { order: 1; flex-basis: 100%; } }
  @media (max-width: 799px) { header { gap: 0 16px; } .steps { gap: 16px; } h1 { font-size: 20px; } header :global(.word) { font-size: 15px; } }
  @keyframes pulse { 50% { opacity: 0.3; } }
</style>
