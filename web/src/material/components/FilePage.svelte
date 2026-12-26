<script lang="ts">
  /** "Dosya ve numune bilgisi": how the file is read, and the specimen it was measured on. */
  import { tip } from '../../lib/tip';
  import { column, t, tr } from '../../lib/i18n.svelte';
  import Field from './Field.svelte';
  import Notes from './Notes.svelte';
  import NumberBox from './NumberBox.svelte';
  import SpecimenInfo from './SpecimenInfo.svelte';
  import { material as app } from '../lib/store.svelte';

  const force = $derived(app.inputs.mode === 'force_extension' || (app.mixed('mode') && app.specimens.some((s) => s.own.mode === 'force_extension')));
  const errFor = (field: string) => (app.error?.field === field ? tr(app.error.message) : null);
  /** The sample file is the app's own, so its column names are translated too. */
  const colName = (c: string) => (app.file?.is_sample ? tr(c) : column(c));

  const MIXED = '(mixed)'; // select value while the specimens differ
  const xHint = $derived(app.mixed('mode') ? null : force ? t('uzama ya da gerinim') : t('mühendislik gerinimi'));
  const yHint = $derived(app.mixed('mode') ? null : force ? t('kuvvet') : t('mühendislik gerilmesi'));
</script>

{#snippet poisson()}
  <Field label={t('Poisson ν')} error={errFor('nu')}>
    <!-- not type="number": the browser would write it in its own language, not the app's -->
    <NumberBox value={app.inputs.nu} onchange={(v) => { if (v !== null) app.setInput('nu', v); }} />
  </Field>
{/snippet}

<div class="content">
  {#if app.table}
    <p class="file name">{app.table.name}</p>
    <div class="grid">{@render poisson()}</div>
    <SpecimenInfo force={false} />
  {:else if app.file}
    <p class="file">{#if app.isAverage}{t('{n} numune', { n: app.specimens.length })}{:else}<span class="name">{app.file.name}</span> · {t('{n} satır', { n: app.file.rows })}{/if}</p>
    <div class="seg" role="group" aria-label={t('Veri türü')}>
      <button class="word" class:on={!force && !app.mixed('mode')} aria-pressed={!force && !app.mixed('mode')} onclick={() => app.setInput('mode', 'stress_strain')}>{t('Gerilme–Gerinim')}</button>
      <button class="word" class:on={force && !app.mixed('mode')} aria-pressed={force && !app.mixed('mode')} onclick={() => app.setInput('mode', 'force_extension')}>{t('Kuvvet–Uzama')}</button>
    </div>
    <div class="grid">
      <Field label={t('X sütunu')} error={errFor('columns')} hint={xHint} quiet>
        <select value={app.mixed('x_col') ? MIXED : app.inputs.x_col} onchange={(e) => app.setInput('x_col', e.currentTarget.value)}>
          {#if app.mixed('x_col')}<option value={MIXED} disabled>{t('numuneye göre')}</option>{/if}
          {#each app.file.columns as c}<option value={c}>{colName(c)}</option>{/each}
        </select>
      </Field>
      <Field label={t('Y sütunu')} hint={yHint} quiet>
        <select value={app.mixed('y_col') ? MIXED : app.inputs.y_col} onchange={(e) => app.setInput('y_col', e.currentTarget.value)}>
          {#if app.mixed('y_col')}<option value={MIXED} disabled>{t('numuneye göre')}</option>{/if}
          {#each app.file.columns as c}<option value={c}>{colName(c)}</option>{/each}
        </select>
      </Field>
      <Field label={t('Devam sütunu')} hint={t('ekstensometre çıkınca')} quiet>
        <select value={app.mixed('x2_col') ? MIXED : app.inputs.x2_col ?? ''}
          use:tip={t('Ekstensometre test sırasında çıkarıldıysa eğri bu sütunla (travers yer değiştirmesi) sürdürülür')}
          onchange={(e) => app.setInput('x2_col', e.currentTarget.value || null)}>
          {#if app.mixed('x2_col')}<option value={MIXED} disabled>{t('numuneye göre')}</option>{/if}
          <option value="">{t('yok')}</option>
          {#each app.file.columns as c}<option value={c}>{colName(c)}</option>{/each}
        </select>
      </Field>
      {@render poisson()}
      <Field label={t('Kesit daralması Z (%)')} error={errFor('Z')} hint={t('koptuğu yerdeki')} quiet>
        <NumberBox placeholder={t('boş')} value={app.inputs.z_pct} onchange={(v) => app.setInput('z_pct', v)} />
      </Field>
    </div>
    <SpecimenInfo {force} />
    <Notes kind="bilgi" />
  {/if}
</div>

<style>
  .content { display: flex; flex-direction: column; gap: 10px; }
  .file { margin: 0; font-size: 16px; color: var(--muted); overflow-wrap: anywhere; }
  .seg { display: flex; flex-wrap: wrap; gap: 0 20px; }
  .seg button { font-size: 16px; }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 6px 18px; }
  .grid :global(.field) { width: auto; }
</style>
