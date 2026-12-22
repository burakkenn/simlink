<script lang="ts">
  /** The one selected case of the result: its curve, 3D, numbers, mesh and line in the table. */
  import { app } from '../lib/store.svelte';
  import { t, tr } from '../lib/i18n.svelte';
  import { caseLabel } from '../lib/view';
</script>

{#if app.rows.length > 1}
  <select aria-label={t('Durum')} value={app.look.i} onchange={(e) => (app.look.i = Number(e.currentTarget.value))}>
    {#each app.rows as r, i (i)}<option value={i}>{caseLabel(app.rows, i)}{r.status === 'tamam' ? '' : ` (${tr(r.status)})`}</option>{/each}
  </select>
{/if}

<style>
  select { align-self: flex-start; max-width: 100%; font-size: 15px; font-weight: 700; background: var(--card); border-color: var(--muted); }
</style>
