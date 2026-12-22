<script lang="ts">
  /** A row opened: the link back, the heading and the content. The specimen beside it stays where it is. */
  import { onMount, type Snippet } from 'svelte';
  import { app } from '../lib/store.svelte';
  import { t } from '../lib/i18n.svelte';

  let { title, children }: { title: string; children: Snippet } = $props();

  let heading: HTMLHeadingElement;
  onMount(() => heading.focus({ preventScroll: true }));
</script>

<section class="page" aria-label={title}>
  <button class="word" onclick={() => app.closePage()}>‹ {app.backTo === 'result' ? t('Sonuca dön') : t('Ölçülere dön')}</button>
  <h2 bind:this={heading} tabindex="-1">{title}</h2>
  {@render children()}
</section>

<style>
  .page { display: flex; flex-direction: column; gap: 14px; }
  .word { align-self: flex-start; font-size: 16px; }
  h2 { margin: -8px 0 0; font-size: 34px; font-weight: 800; letter-spacing: -0.035em; line-height: 1.1; outline: none; }
</style>
