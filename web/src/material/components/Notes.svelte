<script lang="ts">
  import { symHtml } from '../../lib/sym';
  import Icon from './Icon.svelte';
  import { tr } from '../../lib/i18n.svelte';
  import { material as app } from '../lib/store.svelte';

  /** Warnings stand under the name (and on every page); plain information is a quiet line on the page of the file. */
  let { kind }: { kind: 'uyarı' | 'bilgi' } = $props();
  const notes = $derived((app.result?.notes ?? []).filter((n) => n.area === 'genel' && n.kind === kind));
</script>

{#if notes.length}
  <div class="notes" class:quiet={kind === 'bilgi'}>
    {#each notes as n}
      <p class:warn={n.kind === 'uyarı'} class:info={n.kind === 'bilgi'}>
        <Icon name={n.kind === 'uyarı' ? 'warn' : 'info'} size={16} />
        <span>{@html symHtml(tr(n.text))}</span>
      </p>
    {/each}
  </div>
{/if}

<style>
  .notes { display: flex; flex-direction: column; gap: 6px; }
  p { display: flex; align-items: flex-start; gap: 8px; margin: 0; font-size: 14px; line-height: 1.4; }
  p :global(svg) { flex: none; margin-top: 1px; }
  .info { font-size: 13px; color: var(--muted); }
  .warn { font-weight: 600; color: var(--warn); }
</style>
