<script lang="ts">
  import { segPill } from '../../lib/segPill';
  import Field from './Field.svelte';
  import NumberBox from './NumberBox.svelte';
  import { t, tr } from '../../lib/i18n.svelte';
  import { material as app } from '../lib/store.svelte';
  import { area, roundArea, sameArea } from '../lib/area';

  /** Force–extension data needs A₀ and L₀; otherwise everything here is optional. */
  let { force }: { force: boolean } = $props();

  let chosen = $state(false);
  const mixedShape = $derived(app.mixed('shape'));
  const round = $derived(app.inputs.shape === 'round');
  /** a value in there is never out of sight: it goes to the model */
  const filled = $derived((['Lc', 'R', 'Dg'] as const).some((k) => app.inputs[k] !== null || app.mixed(k)));
  const more = $derived(chosen || filled);
  // once open it stays: emptying the last box (to retype it) must not take the boxes away
  $effect(() => { if (filled) chosen = true; });
  const errFor = (field: string) => (app.error?.field === field ? tr(app.error.message) : null);
  const varies = (k: 'D' | 'width' | 'thickness' | 'A0' | 'L0' | 'Lc' | 'R' | 'Dg') => (app.mixed(k) ? t('farklı') : undefined);
  /** "✓ dosyadan" while the box still holds the value read from the file's header. */
  const fromFile = (k: 'A0' | 'L0') =>
    app.file?.defaults_from_file && app.inputs[k] !== null && app.inputs[k] === app.file.defaults[k] ? t('✓ dosyadan') : null;

  const fromSizes = $derived.by(() => {
    const i = app.inputs;
    return round ? area('round', i.D) : area('flat', i.width, i.thickness);
  });
  /** nothing under a typed A₀: it no longer comes from the sizes */
  const areaHint = $derived(fromFile('A0')
    ?? (app.inputs.A0 === null || sameArea(app.inputs.A0, fromSizes)
      ? (round ? t('çaptan, istersen elle yaz') : t('ölçülerden'))
      : null));
</script>

<div class="specimen" role="group" aria-label={t('Numune bilgisi')}>
  <div class="head">
    <h3>{t('Numune bilgisi')}</h3>
    <div class="seg" role="group" aria-label={t('Numune şekli')} use:segPill={'button.on'}>
      <button class:on={!mixedShape && round} aria-pressed={!mixedShape && round} onclick={() => app.setInput('shape', 'round')}>{t('Yuvarlak')}</button>
      <button class:on={!mixedShape && !round} aria-pressed={!mixedShape && !round} onclick={() => app.setInput('shape', 'flat')}>{t('Yassı')}</button>
    </div>
    <span class="note">{force ? t('Kuvvet–uzama için A₀ ve L₀ gerekli.')
      : t('İsteğe bağlı. Boş bırakırsan simülasyon varsayılan ölçüleri kullanır.')}</span>
  </div>
  <div class="row">
    {#if round}
      <Field label={t('Çap D (mm)')}><NumberBox placeholder={varies('D')} value={app.inputs.D} onchange={(v) => app.setInput('D', v)} /></Field>
    {:else}
      <Field label={t('Genişlik W (mm)')}><NumberBox placeholder={varies('width')} value={app.inputs.width} onchange={(v) => app.setInput('width', v)} /></Field>
      <Field label={t('Kalınlık t (mm)')}><NumberBox placeholder={varies('thickness')} value={app.inputs.thickness} onchange={(v) => app.setInput('thickness', v)} /></Field>
    {/if}
    <Field label={t('Kesit A₀ (mm²)')} error={errFor('A0')} hint={areaHint} quiet={!fromFile('A0')}>
      <NumberBox placeholder={varies('A0')} value={app.inputs.A0} shown={(v) => (v === fromSizes ? roundArea(v) : v)} onchange={(v) => app.setInput('A0', v)} />
    </Field>
    <Field label={t('Ölçü boyu L₀ (mm)')} wide error={errFor('L0')} hint={fromFile('L0')}>
      <NumberBox placeholder={varies('L0')} value={app.inputs.L0} onchange={(v) => app.setInput('L0', v)} />
    </Field>
    <button class="more" aria-expanded={more} disabled={filled} onclick={() => (chosen = !chosen)}>
      <span aria-hidden="true">{more ? '▾' : '▸'}</span> {t('Diğer ölçüler (isteğe bağlı)')}
    </button>
  </div>
  {#if more}
    <div class="row">
      <Field label={t('İnce bölge Lc (mm)')} mid><NumberBox placeholder={varies('Lc')} value={app.inputs.Lc} onchange={(v) => app.setInput('Lc', v)} /></Field>
      <Field label={t('Geçiş R (mm)')} mid><NumberBox placeholder={varies('R')} value={app.inputs.R} onchange={(v) => app.setInput('R', v)} /></Field>
      <Field label={round ? t('Tutucu çapı Dg (mm)') : t('Tutucu genişliği (mm)')} mid>
        <NumberBox placeholder={varies('Dg')} value={app.inputs.Dg} onchange={(v) => app.setInput('Dg', v)} />
      </Field>
    </div>
  {/if}
</div>

<style>
  .specimen { display: flex; flex-direction: column; gap: 10px; border-top: 1px solid var(--line); padding-top: 12px; }
  .head { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 14px; }
  h3 { margin: 0; font-size: 13px; }
  .note { font-size: 12px; color: var(--muted); }
  .row { display: flex; flex-wrap: wrap; align-items: flex-start; gap: 10px 12px; }
  .seg { display: inline-flex; gap: 4px; padding: 3px; border-radius: 999px; background: var(--field); }
  .seg button { background: transparent; padding: 5px 14px; }
  .seg button.on { color: var(--tab-active-ink); }
  .more { align-self: flex-start; margin-top: 19px; padding: 7px 6px; background: transparent; font-size: 12px; font-weight: 600;
    color: var(--accent-ink); }
  .more:disabled { opacity: 1; cursor: default; }
</style>
