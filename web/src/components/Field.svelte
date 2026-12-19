<script lang="ts">
  import { symHtml } from '../lib/sym';
  import type { Snippet } from 'svelte';

  let { label, error = null, hint = null, quiet = false, wide = false, mid = false, children }: {
    label: string;
    error?: string | null;
    /** Quiet note under the box, shown when there is no error. */
    hint?: string | null;
    /** The hint is plain help text (grey), not a confirmation (green). */
    quiet?: boolean;
    wide?: boolean;
    mid?: boolean;
    children: Snippet;
  } = $props();
</script>

<label class="field" class:wide class:mid class:bad={!!error}>
  <span class="label">{@html symHtml(label)}</span>
  {@render children()}
  {#if !error && hint}<span class="hint" class:quiet>{@html symHtml(hint)}</span>
  {:else}<span class="err" role={error ? 'alert' : undefined}>{error ?? ''}</span>{/if}
</label>

<style>
  .field { display: flex; flex-direction: column; gap: 4px; min-width: 0; width: 96px; }
  .field.wide { width: 176px; }
  .field.mid { width: 128px; }
  .label { font-size: 11px; font-weight: 600; color: var(--muted); letter-spacing: 0.02em; }
  .field :global(input), .field :global(select) { width: 100%; }
  .bad :global(input), .bad :global(select) { border-color: var(--warn); }
  /* fixed height so an error message never moves the layout */
  .hint { min-height: 15px; font-size: 11px; line-height: 15px; color: var(--accent-ink); font-weight: 600; }
  .hint.quiet { color: var(--muted); font-weight: 400; }
  .err { min-height: 15px; font-size: 11px; line-height: 15px; color: var(--warn); }
</style>
