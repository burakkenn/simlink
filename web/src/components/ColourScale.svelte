<script lang="ts">
  /** What the colours on the specimen mean: nine equal steps from 0 to the largest value of the case.
   *  A number stands at every third step, where two colours meet. */
  import { BANDS } from '../stage/shading';
  import { short } from '../lib/format';
  import { t } from '../lib/i18n.svelte';

  let { kind, max }: { kind: string; max: number } = $props();
  const unit = $derived({ vonmises: ' MPa', deform: ' mm' }[kind] ?? '');
  const top = $derived(kind === 'plastic' ? t('%{v}', { v: short(max) }) : short(max) + unit);
</script>

<div class="scale" role="img" aria-label={t('Renk ölçeği: 0 ile {en} arası', { en: top })}>
  <div class="marks"><span>0</span><span style:left="33.33%">{short(max / 3)}</span><span style:left="66.67%">{short((2 * max) / 3)}</span><span>{top}</span></div>
  <div class="bar">{#each BANDS as c (c)}<span style:background={c}></span>{/each}</div>
</div>

<style>
  .marks { position: relative; display: flex; justify-content: space-between; font-size: 14px; color: var(--muted); }
  .marks span:nth-child(2), .marks span:nth-child(3) { position: absolute; transform: translateX(-50%); }
  /* the outline keeps the light bands visible on the ground */
  .bar { display: flex; height: 12px; margin-top: 2px; border: 1px solid var(--ink); border-radius: 6px; overflow: hidden; }
  .bar span { flex: 1; }
</style>
