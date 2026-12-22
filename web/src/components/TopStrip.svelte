<script lang="ts">
  import ThemeToggle from './ThemeToggle.svelte';
  import LangToggle from './LangToggle.svelte';
  import { app } from '../lib/store.svelte';
  import { t } from '../lib/i18n.svelte';
  import { jobText } from '../lib/view';
  import type { Theme } from '../lib/theme';

  let { theme = $bindable('light') }: { theme: Theme } = $props();
  const state = $derived(app.job?.state ?? 'boşta');
  /** the history card stands beside the sizes and the result */
  const historyShown = $derived(app.step === 'sim' && app.view !== 'pick' && app.historyOpen);

  /** From Malzeme back to where Simülasyon was; pressed there, to the specimens. */
  function openSim() {
    if (app.step === 'mat') app.setStep('sim');
    else app.show('pick');
  }
  /** From a screen without the card, the button first moves to one that has it. */
  function openHistory() {
    if (historyShown) { void app.toggleHistory(); return; }
    app.setStep('sim');
    if (app.view === 'pick') app.show('sizes');
    if (!app.historyOpen) void app.toggleHistory();
  }
</script>

<header class="bar">
  <h1>SimLink</h1>
  <div class="steps" role="group" aria-label={t('Adım')}>
    <button class="word" class:on={app.step === 'mat'} aria-pressed={app.step === 'mat'} onclick={() => app.setStep('mat')}>{t('Malzeme')}</button>
    <button class="word" class:on={app.step === 'sim'} aria-pressed={app.step === 'sim'} onclick={openSim}>{t('Simülasyon')}</button>
  </div>
  {#if app.step === 'sim'}
    <span class="status" class:busy={app.busy} class:bad={state === 'hata'} aria-live="polite">
      <span class="dot"></span>{jobText(app.job, app.templateKey)}
    </span>
  {/if}
  <button class="word hist" class:on={historyShown} aria-expanded={historyShown} onclick={openHistory}>{t('Geçmiş')}</button>
  <LangToggle />
  <ThemeToggle bind:theme />
</header>

<style>
  /* its own ground: a specimen seen from close up passes under it */
  header { position: sticky; top: 0; z-index: 8; display: flex; flex-wrap: wrap; align-items: center; align-content: center; gap: 0 30px;
    height: var(--bar); padding: 0 var(--edge); background: var(--bg); transition: background-color 150ms; }
  h1 { margin: 0 8px 0 0; font-size: 26px; font-weight: 800; letter-spacing: -0.03em; }
  .steps { display: flex; gap: 30px; }
  .hist { margin-left: auto; }
  .status { display: inline-flex; align-items: center; gap: 8px; font-size: 14px; color: var(--muted); }
  .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--off); }
  .busy { color: var(--ink); }
  .busy .dot { background: var(--accent); animation: pulse 1s ease-in-out infinite; }
  .bad .dot { background: var(--bad); }
  @media (max-width: 1099px) { .status { order: 1; flex-basis: 100%; } }
  @media (max-width: 799px) { header { gap: 0 16px; } .steps { gap: 16px; } h1 { font-size: 20px; } header :global(.word) { font-size: 15px; } }
  @keyframes pulse { 50% { opacity: 0.3; } }
</style>
