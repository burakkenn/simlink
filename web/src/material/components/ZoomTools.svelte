<script lang="ts">
  import { tip } from '../../lib/tip';
  import Icon from './Icon.svelte';
  import { t } from '../../lib/i18n.svelte';

  let { canUndo, canRedo, onundo, onredo, onreset, onelastic = null }: {
    canUndo: boolean; canRedo: boolean; onundo: () => void; onredo: () => void; onreset: () => void;
    /** shows the elastic region; null: this chart has none */
    onelastic?: (() => void) | null;
  } = $props();
</script>

<div class="tools" role="toolbar" aria-label={t('Yakınlaştırma geçmişi')}>
  {#if onelastic}<button type="button" aria-label={t('Yakın görünüm · elastik bölge')} use:tip={t('Yakın görünüm · elastik bölge')} onclick={onelastic}><Icon name="zoom" size={18} /></button>{/if}
  <button type="button" aria-label={t('Geri al')} use:tip={t('Geri al')} disabled={!canUndo} onclick={onundo}><Icon name="undo" size={17} /></button>
  <button type="button" aria-label={t('İleri al')} use:tip={t('İleri al')} disabled={!canRedo} onclick={onredo}><Icon name="redo" size={17} /></button>
  <button type="button" aria-label={t('Tümünü göster')} use:tip={t('Tümünü göster')} onclick={onreset}><Icon name="expand" size={17} /></button>
</div>

<style>
  .tools { display: flex; gap: 4px; }
  button { width: 38px; height: 38px; padding: 0; display: grid; place-items: center; background: none; border-radius: 10px; }
  button:hover:not(:disabled) { background: var(--field); }
  button:disabled { opacity: 0.45; cursor: default; }
</style>
