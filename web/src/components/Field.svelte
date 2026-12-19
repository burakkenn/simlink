<script lang="ts">
  import { symHtml, symInHtml } from '../lib/sym';
  import type { Snippet } from 'svelte';

  let { label, error = null, wide = false, children }: {
    label: string;
    error?: string | null;
    wide?: boolean;
    children: Snippet;
  } = $props();
</script>

<label class="field" class:wide class:bad={!!error}>
  <span class="label">{@html symHtml(label)}</span>
  {@render children()}
  <span class="err" role={error ? 'alert' : undefined}>{error ?? ''}</span>
</label>

<style>
  .field { display: flex; flex-direction: column; gap: 4px; min-width: 0; width: 96px; }
  .field.wide { width: 176px; }
  .label { font-size: 11px; font-weight: 600; color: var(--muted); letter-spacing: 0.02em; }
  .field :global(input), .field :global(select) { width: 100%; }
  .bad :global(input), .bad :global(select) { border-color: var(--bad); }
  /* fixed height so an error message never moves the layout */
  .err { min-height: 15px; font-size: 11px; line-height: 15px; color: var(--bad); }
</style>
