<script lang="ts">
  /** What the colours on the specimen mean: nine equal steps from 0 to the largest value of the case. */
  import { BANDS } from '../stage/shading';
  import { short } from '../lib/format';
  import { t } from '../lib/i18n.svelte';

  let { kind, max }: { kind: string; max: number } = $props();
  const unit = $derived({ vonmises: ' MPa', deform: ' mm' }[kind] ?? '');
</script>

<div class="scale" role="img" aria-label={t('Renk ölçeği: 0 ile {en} arası', { en: short(max) + unit })}>
  <div class="ends"><span>0{unit}</span><span>{short(max)}{unit}</span></div>
  <div class="bar">{#each BANDS as c (c)}<span style:background={c}></span>{/each}</div>
</div>

<style>
  .ends { display: flex; justify-content: space-between; font-size: 14px; color: var(--muted); }
  /* the outline keeps the light bands visible on the ground */
  .bar { display: flex; height: 12px; margin-top: 2px; border: 1px solid var(--ink); border-radius: 6px; overflow: hidden; }
  .bar span { flex: 1; }
</style>
