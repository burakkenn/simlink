<script lang="ts">
  import Field from './Field.svelte';
  import NumberBox from './NumberBox.svelte';
  import { app } from '../lib/store.svelte';
  import { mdToHtml } from '../lib/markdown';
  import { FLAT_SOLVE_MIN, isTensile, paramBadge } from '../lib/view';

  const t = $derived(app.template);
</script>

{#if t}
  <section class="card pad">
    <div class="head">
      <h2>Geometri ve yük</h2>
      {#if isTensile(t.key)}
        <div class="seg" role="group" aria-label="Model şekli">
          <button class:on={app.modelShape === 'round'} onclick={() => app.setModelShape('round')}>Yuvarlak</button>
          <button class:on={app.modelShape === 'flat'} onclick={() => app.setModelShape('flat')}>Yassı</button>
        </div>
      {/if}
    </div>
    <div class="grid">
      {#each t.params as p (p.name)}
        {@const badge = paramBadge(app.origins[t.key]?.[p.name], app.missing[t.key]?.[p.name])}
        <Field label={`${p.label} [${p.unit}]`} wide>
          <NumberBox value={app.base[p.name] ?? p.default} onchange={(v) => app.setParam(p.name, v)} />
          {#if badge}<span class="badge" class:warn={badge.warn}>{badge.text}</span>{/if}
        </Field>
      {/each}
    </div>
    {#if t.key === 'flat'}
      <p class="note"><b>Model:</b> yassı numunenin 3B sekizde biri (katı elemanlar). Çözüm yaklaşık
        {FLAT_SOLVE_MIN} dakika sürer; yuvarlakta ~1 dakika.</p>
    {/if}
    <details>
      <summary>Model nasıl kuruldu?</summary>
      <div class="md">{@html mdToHtml(t.explanation_md)}</div>
    </details>
  </section>
{/if}

<style>
  .pad { padding: 16px 18px; display: flex; flex-direction: column; gap: 10px; }
  h2 { margin: 0; font-size: 15px; }
  .head { display: flex; align-items: center; gap: 14px; }
  .note { margin: 0; font-size: 13px; color: var(--muted); }
  .seg { display: inline-flex; gap: 4px; padding: 3px; border-radius: 999px; background: var(--field); }
  .seg button { background: transparent; padding: 5px 14px; }
  .seg button.on { background: var(--tab-active); color: var(--tab-active-ink); }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(176px, 1fr)); gap: 4px 14px; }
  .grid :global(.field) { width: auto; }
  .badge { align-self: flex-start; font-size: 11px; line-height: 16px; padding: 0 8px; border-radius: 999px;
    background: var(--tint); color: var(--accent-ink); }
  .badge.warn { background: color-mix(in srgb, var(--warn) 18%, transparent); color: var(--warn); }
  details { border-top: 1px solid var(--line); padding-top: 10px; }
  summary { cursor: pointer; font-weight: 600; color: var(--accent-ink); }
  .md { color: var(--ink); font-size: 13px; max-width: 760px; }
  .md :global(p), .md :global(ul), .md :global(ol) { margin: 8px 0; }
  .md :global(li) { margin: 3px 0; }
</style>
