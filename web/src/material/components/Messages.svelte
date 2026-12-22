<script lang="ts">
  /** What went wrong and what to look out for: in the panel and on every page, so a change made on a page is answered there. */
  import { tr } from '../../lib/i18n.svelte';
  import { errorPage, type MatPage } from '../lib/pages';
  import { material as app } from '../lib/store.svelte';
  import Notes from './Notes.svelte';

  /** page: shows the errors of its own boxes itself */
  let { page = null }: { page?: MatPage | null } = $props();
  const error = $derived(app.error && (page === null || errorPage(app.error.field) !== page) ? tr(app.error.message) : null);
</script>

{#if error || app.skipped || app.result?.notes.length}
  <div class="messages">
    {#if error}<p class="err" role="alert">{error}</p>{/if}
    {#if app.skipped}<p class="err" role="alert">{tr(app.skipped)}</p>{/if}
    <Notes kind="uyarı" />
  </div>
{/if}

<style>
  .messages { display: flex; flex-direction: column; gap: 6px; }
  .messages:not(:has(> *)) { display: none; }
  p { margin: 0; font-size: 14px; font-weight: 600; line-height: 1.4; color: var(--bad); overflow-wrap: anywhere; }
</style>
