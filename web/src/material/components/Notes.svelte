<script lang="ts">
  import { symHtml } from '../../lib/sym';
  import Icon from './Icon.svelte';
  import { tr } from '../../lib/i18n.svelte';
  import { material as app } from '../lib/store.svelte';

  /** Warnings stand above the chart; plain information is a quiet line under it. */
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
  .notes { display: flex; flex-direction: column; gap: 4px; }
  p { display: flex; align-items: flex-start; gap: 8px; margin: 0; padding: 6px 12px; border-radius: 9px; font-size: 13px; }
  p :global(svg) { flex: none; margin-top: 1px; }
  .info { color: var(--accent-ink); background: var(--tint); }
  .quiet { padding: 0 18px 14px; gap: 2px; }
  .quiet p { padding: 0; font-size: 12px; color: var(--muted); background: none; }
  .warn { color: var(--warn); background: color-mix(in srgb, var(--warn) 12%, transparent); }
</style>
