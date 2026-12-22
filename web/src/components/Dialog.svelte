<script lang="ts">
  /** A box over everything. The browser keeps the focus inside, closes it on Escape and gives the focus back. */
  import { onMount, type Snippet } from 'svelte';
  import { t } from '../lib/i18n.svelte';

  let { label, onclose, children }: { label: string; onclose: () => void; children: Snippet } = $props();
  let box: HTMLDialogElement;
  onMount(() => {
    box.showModal();
    return () => box.close();
  });
</script>

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
<dialog bind:this={box} aria-label={label} {onclose} onclick={(e) => { if (e.target === box) box.close(); }}>
  <div class="in">
    <button class="word" onclick={() => box.close()}>{t('Kapat')}</button>
    {@render children()}
  </div>
</dialog>

<style>
  dialog { width: min(1000px, calc(100vw - 48px)); max-height: calc(100vh - 48px); padding: 0; overflow-y: auto; border: 0; border-radius: 14px;
    background: var(--card); color: var(--ink); }
  dialog::backdrop { background: rgb(0 0 0 / 0.6); }
  .in { display: flex; flex-direction: column; padding: 6px 18px 18px; }
  .word { align-self: flex-end; font-size: 16px; text-decoration: underline; text-underline-offset: 4px; }
</style>
