<script lang="ts">
  import { segPill } from '../lib/segPill';
  import Field from './Field.svelte';
  import NumberBox from './NumberBox.svelte';
  import { app } from '../lib/store.svelte';
  import { rich, t, tr } from '../lib/i18n.svelte';
  import { mdToHtml } from '../lib/markdown';
  import { FLAT_SOLVE_MIN, isTensile, paramBadge } from '../lib/view';

  const tpl = $derived(app.template);
</script>

{#if tpl}
  <section class="card pad">
    <div class="head">
      <h2>{t('Geometri ve yük')}</h2>
      {#if isTensile(tpl.key)}
        <span class="shape-lbl">{t('Model şekli')}</span>
        <div class="seg" role="group" aria-label={t('Model şekli')} use:segPill={'button.on'}>
          <button class:on={app.modelShape === 'round'} onclick={() => app.setModelShape('round')}>{t('Yuvarlak')}</button>
          <button class:on={app.modelShape === 'flat'} onclick={() => app.setModelShape('flat')}>{t('Yassı')}</button>
        </div>
      {/if}
    </div>
    <div class="grid">
      {#each tpl.params as p (p.name)}
        {@const badge = paramBadge(app.origins[tpl.key]?.[p.name], app.missing[tpl.key]?.[p.name])}
        <Field label={`${tr(p.label)} [${p.unit}]`} wide>
          <NumberBox value={app.base[p.name] ?? p.default} onchange={(v) => app.setParam(p.name, v)} />
          {#if badge}<span class="badge" class:warn={badge.warn}>{tr(badge.text)}</span>{/if}
        </Field>
      {/each}
    </div>
    {#if tpl.key === 'flat'}
      <p class="note">{@html rich(t('**Model:** yassı numunenin 3B sekizde biri (katı elemanlar). Çözüm yaklaşık {dk} dakika sürer; yuvarlakta ~1 dakika.', { dk: FLAT_SOLVE_MIN }))}</p>
    {/if}
    <details>
      <summary>{t('Model nasıl kuruldu?')}</summary>
      <div class="md">{@html mdToHtml(tpl.explanation_md, tr)}</div>
    </details>
  </section>
{/if}

<style>
  .pad { padding: 16px 18px; display: flex; flex-direction: column; gap: 10px; }
  h2 { margin: 0; font-size: 15px; }
  .head { display: flex; align-items: center; gap: 14px; }
  .shape-lbl { font-size: 12px; color: var(--muted); margin-right: -6px; }
  .note { margin: 0; font-size: 13px; color: var(--muted); }
  .seg { display: inline-flex; gap: 4px; padding: 3px; border-radius: 999px; background: var(--field); }
  .seg button { background: transparent; padding: 5px 14px; }
  .seg button.on { color: var(--tab-active-ink); } /* the sliding pill (lib/segPill.ts) is the dark box */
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
