<script lang="ts">
  /** Which side of Simülasyon is on screen. */
  import { tick } from 'svelte';
  import { t } from '../lib/i18n.svelte';
  import { app } from '../lib/store.svelte';
  import { part } from './store.svelte';

  /** what is chosen here is the pick screen of that side, not what was left open there */
  function choose(bay: 'own' | 'ready') {
    if (bay === part.bay) return;
    if (bay === 'own') part.go('pick');
    else app.show('pick');
    part.setBay(bay);
    void tick().then(() => document.querySelector<HTMLElement>('.bays .on')?.focus()); // the other side has buttons of its own
  }
</script>

<div class="bays" role="group" aria-label={t('Neyi çözeceksin')}>
  <button class="word" class:on={part.bay === 'own'} aria-pressed={part.bay === 'own'} onclick={() => choose('own')}>{t('Kendi parçan')}</button>
  <button class="word" class:on={part.bay === 'ready'} aria-pressed={part.bay === 'ready'} onclick={() => choose('ready')}>{t('Hazır numuneler')}</button>
</div>

<style>
  .bays { position: fixed; z-index: 4; left: var(--edge); top: var(--bar); display: flex; align-items: center; gap: 26px; }
  @media (max-width: 999px) { .bays { gap: 18px; } .bays button { font-size: 16px; } }
</style>
