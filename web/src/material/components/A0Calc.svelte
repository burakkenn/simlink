<script lang="ts">
  import { segPill } from '../../lib/segPill';
  import { tip } from '../../lib/tip';
  import Icon from './Icon.svelte';
  import { t } from '../../lib/i18n.svelte';
  import { parseNum } from '../../lib/parse';
  import { area, roundArea } from '../lib/area';
  import { num } from '../lib/format';

  let { disabled = false, onapply }: { disabled?: boolean; onapply: (v: number) => void } = $props();

  let open = $state(false);
  let shape = $state<'flat' | 'round'>('flat');
  let a = $state('');
  let b = $state('');
  let box: HTMLDivElement | undefined = $state();

  const value = $derived(area(shape, parseNum(a), parseNum(b)));

  function apply() {
    if (value === null) return;
    onapply(roundArea(value));
    open = false;
  }

  function outside(e: MouseEvent) {
    if (open && box && !box.contains(e.target as Node)) open = false;
  }
  function key(e: KeyboardEvent) {
    if (open && e.key === 'Escape') open = false;
  }
</script>

<svelte:window onmousedown={outside} onkeydown={key} />

<div class="calc" bind:this={box}>
  <button class="icon" {disabled} use:tip={t('Kesit alanını hesapla')} aria-label={t('Kesit alanını hesapla')}
    aria-expanded={open} onclick={() => (open = !open)}>
    <Icon name="calc" size={16} />
  </button>
  {#if open}
    <div class="pop card" role="dialog" aria-label={t('Kesit alanı')}>
      <h3>{t('Kesit alanı (A₀)')}</h3>
      <div class="seg" role="group" aria-label={t('Kesit şekli')} use:segPill={'button.on'}>
        <button class:on={shape === 'round'} onclick={() => (shape = 'round')}>{t('Yuvarlak')}</button>
        <button class:on={shape === 'flat'} onclick={() => (shape = 'flat')}>{t('Yassı')}</button>
      </div>
      <div class="ins">
        {#if shape === 'flat'}
          <label><span>{t('Genişlik (mm)')}</span><input class="mono" inputmode="decimal" bind:value={a} /></label>
          <span class="x">×</span>
          <label><span>{t('Kalınlık (mm)')}</span><input class="mono" inputmode="decimal" bind:value={b} /></label>
        {:else}
          <label><span>{t('Çap (mm)')}</span><input class="mono" inputmode="decimal" bind:value={a} /></label>
        {/if}
      </div>
      <p class="res mono">= {value === null ? '—' : num(roundArea(value), 2)} mm²</p>
      <div class="acts">
        <button onclick={() => (open = false)}>{t('Vazgeç')}</button>
        <button class="primary" disabled={value === null} onclick={apply}>{t('Uygula')}</button>
      </div>
      <p class="tip">{t('Yuvarlak kesitte çap girilir: A₀ = π·d²/4')}</p>
    </div>
  {/if}
</div>

<style>
  .calc { position: relative; margin-top: 19px; margin-left: -6px; }
  .icon { padding: 7px 8px; display: inline-flex; }
  .pop {
    position: absolute; z-index: 20; top: calc(100% + 6px); left: 0; width: 280px;
    transform-origin: top left; animation: pop 150ms var(--ease-out);
    padding: 14px 16px; display: flex; flex-direction: column; gap: 10px;
    box-shadow: var(--shadow-card), 0 12px 32px rgba(20, 26, 34, 0.14);
  }
  h3 { margin: 0; font-size: 14px; }
  .seg { display: inline-flex; align-self: flex-start; gap: 4px; padding: 3px; border-radius: 999px; background: var(--field); }
  .seg button { background: transparent; padding: 4px 14px; }
  .seg button.on { color: var(--tab-active-ink); }
  .ins { display: flex; align-items: flex-end; gap: 8px; }
  .ins label { display: flex; flex-direction: column; gap: 4px; flex: 1; min-width: 0; }
  .ins span { font-size: 11px; font-weight: 600; color: var(--muted); }
  .ins input { width: 100%; }
  .x { padding-bottom: 8px; color: var(--muted); }
  .res { margin: 0; font-size: 16px; font-weight: 600; color: var(--accent-ink); }
  .acts { display: flex; justify-content: flex-end; gap: 8px; }
  .tip { margin: 0; font-size: 11px; color: var(--muted); }
  @keyframes pop { from { opacity: 0; transform: scale(0.96); } }
</style>
