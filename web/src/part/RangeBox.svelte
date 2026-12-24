<script lang="ts">
  /** Whether the chosen size is solved as it is or at several values. */
  import NumberBox from '../components/NumberBox.svelte';
  import { t } from '../lib/i18n.svelte';
  import { size } from './sizes.svelte';
  import { part } from './store.svelte';

  const r = part.range, s = part.sizing;
  const mine = $derived(!!r.box && !!s.key && r.box.keys.includes(s.key));
</script>

<div class="two" role="group" aria-label={t('Nasıl çözülsün')}>
  <button class="word" class:on={!mine} aria-pressed={!mine} onclick={() => { if (mine) r.clear(); }}>{t('Tek ölçü')}</button>
  <button class="word" class:on={mine} aria-pressed={mine} onclick={() => { if (!mine) r.start(); }}>{t('Aralıkta çöz')}</button>
</div>
{#if mine && r.box}
  <div class="row">
    <label><span>{t('Başlangıç')} (mm)</span><NumberBox label={t('Başlangıç')} value={r.box.a} onchange={(a) => r.set({ a })} /></label>
    <label><span>{t('Bitiş')} (mm)</span><NumberBox label={t('Bitiş')} value={r.box.b} onchange={(b) => r.set({ b })} /></label>
    <label><span>{t('Kaç ölçü')}</span><NumberBox label={t('Kaç ölçü')} value={r.box.n} onchange={(n) => r.set({ n })} /></label>
  </div>
  {#if r.bad}<p class="err" role="alert">{r.bad}</p>
  {:else}<p class="small">{t('Çözülecek:')} <b>{r.steps.map(size).join(' · ')} mm</b></p>{/if}
{/if}

<style>
  .two { display: flex; gap: 26px; }
  .row { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin: 4px 0 8px; }
  label { display: grid; gap: 4px; font-size: 13px; color: var(--muted); }
  label :global(input) { width: 100%; }
  .small b { color: var(--ink); font-variant-numeric: tabular-nums; }
</style>
