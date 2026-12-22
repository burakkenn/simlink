<script lang="ts">
  /** "E hesap aralığı": the range as numbers, or an E that is typed in and not measured. */
  import { rich, t, tr } from '../../lib/i18n.svelte';
  import { num } from '../lib/format';
  import { material as app } from '../lib/store.svelte';
  import Field from './Field.svelte';
  import NumberBox from './NumberBox.svelte';
  import RangeControl from './RangeControl.svelte';

  const res = $derived(app.result);
  const errFor = (field: string) => (app.error?.field === field ? tr(app.error.message) : null);
</script>

<div class="content">
  {#if app.inputs.E_fixed !== null}
    <div class="fixed">
      {#if app.stale}
        {t('Hesap güncellenemedi. Sonuçlar önceki geçerli girdilere ait.')}
      {:else}
        {@html rich(t('**E sabit: {E} GPa.** E veriden hesaplanmaz; E doğrusu bu eğimle eğrinin ilk yükleme bölümüne oturtulur ve Rp0,2 bu doğruya göre aranır.',
          { E: num(app.inputs.E_fixed, 1) }))}
      {/if}
      {#if res?.results.E_measured && !app.stale}
        {@const m = res.results.E_measured / 1000}
        <p class="measured">{t('Veriden ölçülen E (karşılaştırma için): {E} GPa · Fark %{v}',
          { E: num(m, 1), v: num(Math.abs((m - app.inputs.E_fixed) / app.inputs.E_fixed * 100), 0) })}</p>
      {/if}
    </div>
  {:else if app.isAverage}
    <p>{t('Her numunenin aralığı kendine ait. Değiştirmek için Numuneler satırından bir numune seç.')}</p>
  {:else}
    <RangeControl value={app.inputs.range} auto={res?.auto_range ?? [0, 1]} max={res ? Math.ceil(res.stress_max) : 1} disabled={!res}
      error={app.error?.field === 'range' ? app.error.message : null} onchange={(r) => app.setInput('range', r)} />
  {/if}
  <Field label={t('E sabit (GPa)')} wide error={errFor('E_fixed')} hint={app.inputs.E_fixed === null ? t('boş: otomatik bulunur') : t('Rp0,2 bu E ile bulunur')} quiet>
    <NumberBox placeholder={t('otomatik')} value={app.inputs.E_fixed} onchange={(v) => app.setInput('E_fixed', v)} />
  </Field>
</div>

<style>
  .content { display: flex; flex-direction: column; gap: 18px; }
  .fixed { font-size: 15px; line-height: 1.45; }
  p { margin: 0; font-size: 14px; color: var(--muted); }
  .fixed p { margin-top: 6px; }
</style>
