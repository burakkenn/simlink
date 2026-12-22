<script lang="ts">
  /** "Diğer ölçüler": every size without a slider of its own, and how the model is built. */
  import Field from './Field.svelte';
  import NumberBox from './NumberBox.svelte';
  import { app } from '../lib/store.svelte';
  import { t, tr } from '../lib/i18n.svelte';
  import { mdToHtml } from '../lib/markdown';
  import { invalidSize, otherSizes } from '../lib/mainSizes';
  import { paramBadge } from '../lib/view';

  const tpl = $derived(app.template);
  const bad = $derived(invalidSize(app));
</script>

{#if tpl}
  <div class="content">
    <div class="grid">
      {#each otherSizes(tpl) as p (p.name)}
        {@const badge = paramBadge(app.origins[tpl.key]?.[p.name], app.missing[tpl.key]?.[p.name])}
        {@const error = bad?.page === 'more' && bad.name === p.name ? tr(bad.reason) : null}
        <Field label={`${tr(p.label)} [${p.unit}]`} {error} wide>
          <NumberBox invalid={!!error} value={app.base[p.name] ?? p.default} onchange={(v) => app.setParam(p.name, v)} />
          {#if badge}<span class="badge" class:warn={badge.warn}>{tr(badge.text)}</span>{/if}
        </Field>
      {/each}
    </div>
    <details>
      <summary>{t('Model nasıl kuruldu?')}</summary>
      <div class="md">{@html mdToHtml(tpl.explanation_md, tr)}</div>
    </details>
  </div>
{/if}

<style>
  .content { display: flex; flex-direction: column; gap: 10px; }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 4px 18px; }
  .grid :global(.field) { width: auto; }
  .badge { font-size: 12px; line-height: 16px; color: var(--muted); }
  .badge.warn { color: var(--warn); }
  details { border-top: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); padding-top: 12px; }
  summary { cursor: pointer; font-weight: 700; }
  .md { font-size: 13px; }
  .md :global(p), .md :global(ul), .md :global(ol) { margin: 8px 0; }
  .md :global(ul), .md :global(ol) { padding-left: 20px; }
  .md :global(li) { margin: 3px 0; }
</style>
