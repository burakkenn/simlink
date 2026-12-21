<script lang="ts">
  import { segPill } from '../lib/segPill';
  import ThemeToggle from './ThemeToggle.svelte';
  import LangToggle from './LangToggle.svelte';
  import Icon from './Icon.svelte';
  import { app } from '../lib/store.svelte';
  import { t } from '../lib/i18n.svelte';
  import { isTensile, jobText, TEMPLATE_NAMES } from '../lib/view';
  import type { Theme } from '../lib/theme';

  let { theme = $bindable('light') }: { theme: Theme } = $props();
  const state = $derived(app.job?.state ?? 'boşta');
  /** On Malzeme the history card does not exist, so the button first moves to Simülasyon. */
  function openHistory() {
    if (app.step === 'mat') {
      app.setStep('sim');
      if (!app.historyOpen) void app.toggleHistory();
    } else void app.toggleHistory();
  }
</script>

<header class="strip card">
  <div class="row">
    <h1>SimLink</h1>
    <div class="seg" role="group" aria-label={t('Adım')} use:segPill={'button.on'}>
      <button class:on={app.step === 'mat'} aria-pressed={app.step === 'mat'} onclick={() => app.setStep('mat')}>1 · {t('Malzeme')}</button>
      <button class:on={app.step === 'sim'} aria-pressed={app.step === 'sim'} onclick={() => app.setStep('sim')}>2 · {t('Simülasyon')}</button>
    </div>
    <span class="spacer"></span>
    <button class="hist" class:on={app.step === 'sim' && app.historyOpen} aria-expanded={app.step === 'sim' && app.historyOpen} onclick={openHistory}>
      <Icon name="clock" size={16} /> {t('Geçmiş')}
    </button>
    {#if app.step === 'sim'}
      <span class="status" class:busy={app.busy} class:bad={state === 'hata'} aria-live="polite">
        <span class="dot"></span>{jobText(app.job, app.templateKey)}
      </span>
    {/if}
    <LangToggle />
    <ThemeToggle bind:theme />
  </div>
  {#if app.step === 'sim'}
    <div class="row">
      <span class="lbl">{t('Analiz')}:</span>
      <div class="seg" role="group" aria-label={t('Analiz')} use:segPill={'button.on'}>
        {#each app.templates.filter((x) => x.key !== 'flat') as tpl}
          {@const pull = tpl.key === 'tensile'}
          <button class:on={pull ? isTensile(app.templateKey) : app.templateKey === tpl.key}
                  onclick={() => app.selectTemplate(pull ? app.tensileKey : tpl.key)}>
            {t(TEMPLATE_NAMES[tpl.key])}
          </button>
        {/each}
      </div>
    </div>
  {/if}
</header>

<style>
  .strip { padding: 12px 18px; display: flex; flex-direction: column; gap: 10px; }
  .row { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 14px; }
  .lbl { font-size: 12px; color: var(--muted); margin-right: -6px; }
  h1 { margin: 0 8px 0 0; font-size: 18px; }
  .seg { display: inline-flex; gap: 4px; padding: 3px; border-radius: 999px; background: var(--field); }
  .seg button { background: transparent; padding: 5px 14px; }
  .seg button.on { color: var(--tab-active-ink); } /* the sliding pill (lib/segPill.ts) is the dark box */
  .spacer { flex: 1; }
  .hist { display: inline-flex; align-items: center; gap: 6px; background: transparent; color: var(--muted); }
  .hist.on { background: var(--field); color: var(--ink); }
  .status { display: inline-flex; align-items: center; gap: 8px; font-size: 12px; color: var(--muted); }
  .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--off); }
  .busy { color: var(--ink); }
  .busy .dot { background: var(--accent); animation: pulse 1s ease-in-out infinite; }
  .bad .dot { background: var(--bad); }
  @media (max-width: 1099px) { .row { gap: 10px 8px; } .seg button { padding: 5px 10px; } } /* the longer English names fit on one line */
  @keyframes pulse { 50% { opacity: 0.3; } }
</style>
