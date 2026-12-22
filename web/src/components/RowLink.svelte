<script lang="ts">
  /** A topic as one line; pressing it turns the panel to its page. */
  import { symHtml } from '../lib/sym';

  let { name, state, bad = false, page, onclick }: {
    name: string;
    /** short text on the right */
    state: string;
    /** something behind this row must be corrected */
    bad?: boolean;
    /** the page's key: the focus comes back here when it closes */
    page: string;
    onclick: () => void;
  } = $props();
</script>

<button class="row-link" class:bad data-row={page} {onclick}>
  <span class="name">{name}</span>
  <span class="state">{#if bad}<span aria-hidden="true">⚠</span>{/if}{@html symHtml(state)}</span>
  <svg width="7" height="12" viewBox="0 0 7 12" aria-hidden="true"><path d="M1 1l5 5-5 5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" /></svg>
</button>

<style>
  .row-link { display: flex; align-items: center; gap: 8px; width: 100%; min-height: 46px; padding: 6px 2px; border-radius: 0;
    border-bottom: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); background: none; text-align: left; font-size: 16px; }
  .row-link:last-child { border-bottom: 0; }
  .row-link:hover:not(:disabled) { background: none; }
  .row-link:hover .name { text-decoration: underline; text-underline-offset: 4px; }
  .name { flex: 1; font-weight: 700; }
  .state { color: var(--muted); }
  .state span { margin-right: 5px; }
  .bad .state { color: var(--bad); font-weight: 700; }
  svg { flex: none; }
</style>
