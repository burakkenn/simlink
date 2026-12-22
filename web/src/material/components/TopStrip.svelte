<script lang="ts">
  import { segPill } from '../../lib/segPill';
  import { tip } from '../../lib/tip';
  import Icon from './Icon.svelte';
  import { column, t, tr } from '../../lib/i18n.svelte';
  import Field from './Field.svelte';
  import NumberBox from './NumberBox.svelte';
  import SpecimenInfo from './SpecimenInfo.svelte';
  import { ACCEPT } from '../lib/files';
  import ThemeToggle from '../../components/ThemeToggle.svelte';
  import LangToggle from '../../components/LangToggle.svelte';
  import { material as app } from '../lib/store.svelte';
  import type { Theme } from '../../lib/theme';

  let { theme = $bindable('light'), embedded = false }: { theme?: Theme; embedded?: boolean } = $props();

  let picker: HTMLInputElement;
  let adder: HTMLInputElement;
  const off = $derived(!app.hasWork);
  const force = $derived(app.inputs.mode === 'force_extension' || (app.mixed('mode') && app.specimens.some((s) => s.own.mode === 'force_extension')));
  const errFor = (...fields: string[]) =>
    app.error && fields.includes(app.error.field) ? tr(app.error.message) : null;
  const general = $derived(errFor('genel'));
  /** The sample file is the app's own, so its column names are translated too. */
  const colName = (c: string) => (app.file?.is_sample ? tr(c) : column(c));

  const MIXED = '(mixed)'; // select value while the specimens differ
  const xHint = $derived(off || app.mixed('mode') ? null : force ? t('uzama ya da gerinim') : t('mühendislik gerinimi'));
  const yHint = $derived(off || app.mixed('mode') ? null : force ? t('kuvvet') : t('mühendislik gerilmesi'));

  /** Long names keep their start and their end (extension and last characters tell files apart). */
  const middle = (name: string) => (name.length > 21 ? `${name.slice(0, 10)}…${name.slice(-10)}` : name);

  function added() {
    void app.addFiles([...(adder.files ?? [])]);
    adder.value = '';
  }

  function picked() {
    void app.loadFiles([...(picker.files ?? [])]);
    picker.value = '';
  }
</script>

<header class="strip card">
  <div class="row">
    {#if !embedded}<h1>MaterialFit</h1>{/if}

    {#if app.hasWork}
      <label class="title" use:tip={t('Çalışmanın adı: son çalışmalar listesinde ve kaydedilen dosyaların adında görünür')}>
        <Icon name="pencil" size={14} />
        <input value={app.title} placeholder={t('adsız')} maxlength="60" aria-label={t('Çalışma adı')}
          oninput={(e) => app.setTitle(e.currentTarget.value)} />
      </label>
      {#if app.table}
        <span class="chip" use:tip={app.table.name}><Icon name="file" size={16} /><span class="name">{middle(app.table.name)}</span></span>
        <span class="kind">{t('Workbench tablosu')}</span>
      {:else if app.file}
        <span class="chip" use:tip={app.isAverage ? undefined : `${app.file.name} · ${t('{n} satır', { n: app.file.rows })}`}>
          <Icon name="file" size={16} />
          {#if app.isAverage}
            <span class="name">{t('{n} numune', { n: app.specimens.length })}</span>
          {:else}
            <span class="name">{middle(app.file.name)}</span>
          {/if}
        </span>
        {#if !app.file.is_sample}
          <button onclick={() => adder.click()} use:tip={t('Aynı malzemenin başka deneylerini ekle')}><Icon name="plus" size={16} /> {t('Numune ekle')}</button>
        {/if}
      {/if}
      <button class="quiet" onclick={() => app.reset()}><Icon name="reset" size={16} /> {t('Boş hâle dön')}</button>
    {:else}
      <button class="primary" onclick={() => picker.click()}><Icon name="upload" size={16} /> {t('Dosya yükle')}</button>
      <button onclick={() => app.loadSample()}><Icon name="flask" size={16} /> {t('Örnek veri')}</button>
    {/if}
    <!-- with no file loaded the drop zone shows the file error itself -->
    {#if (app.hasWork && errFor('file')) || app.skipped}<span class="fileerr" role="alert">{(app.hasWork && errFor('file')) || tr(app.skipped ?? '')}</span>{/if}
    <input bind:this={picker} type="file" accept={ACCEPT} multiple hidden onchange={picked} />
    <input bind:this={adder} type="file" accept={ACCEPT} multiple hidden onchange={added} />

    {#if !app.table}
      <div class="seg" role="group" aria-label={t('Veri türü')} use:segPill={'button.on'}>
        <button class:on={!force && !app.mixed('mode')} disabled={off} onclick={() => app.setInput('mode', 'stress_strain')}>{t('Gerilme–Gerinim')}</button>
        <button class:on={force && !app.mixed('mode')} disabled={off} onclick={() => app.setInput('mode', 'force_extension')}>{t('Kuvvet–Uzama')}</button>
      </div>
    {/if}

    <span class="spacer"></span>
    <span class="status" aria-live="polite">{app.busy ? t('Hesaplanıyor…') : ''}</span>
    {#if !embedded}
      <LangToggle />
      <ThemeToggle bind:theme />
    {/if}
  </div>

  {#if app.table}
  <div class="row inputs">
    <Field label="E (GPa)" hint={t('tabloda yazmaz, sen gir')} quiet>
      <NumberBox value={app.tableE} onchange={(v) => app.setTableE(v)} />
    </Field>
    <Field label={t('Poisson ν')}>
      <NumberBox value={app.inputs.nu} onchange={(v) => { if (v !== null) app.setInput('nu', v); }} />
    </Field>
    <p class="general" role={general ? 'alert' : undefined}>{general ?? ''}</p>
  </div>
  <SpecimenInfo force={false} />
  {:else if app.file}
  <div class="row inputs">
    <Field label={t('X sütunu')} wide error={errFor('columns')} hint={xHint} quiet>
      <select disabled={off} value={app.mixed('x_col') ? MIXED : app.inputs.x_col} onchange={(e) => app.setInput('x_col', e.currentTarget.value)}>
        {#if app.mixed('x_col')}<option value={MIXED} disabled>{t('numuneye göre')}</option>{/if}
        {#each app.file?.columns ?? [] as c}<option value={c}>{colName(c)}</option>{/each}
      </select>
    </Field>
    <Field label={t('Y sütunu')} wide hint={yHint} quiet>
      <select disabled={off} value={app.mixed('y_col') ? MIXED : app.inputs.y_col} onchange={(e) => app.setInput('y_col', e.currentTarget.value)}>
        {#if app.mixed('y_col')}<option value={MIXED} disabled>{t('numuneye göre')}</option>{/if}
        {#each app.file?.columns ?? [] as c}<option value={c}>{colName(c)}</option>{/each}
      </select>
    </Field>
    <Field label={t('Devam sütunu')} wide hint={t('ekstensometre çıkınca')} quiet>
      <select disabled={off} value={app.mixed('x2_col') ? MIXED : app.inputs.x2_col ?? ''}
        use:tip={t('Ekstensometre deney ortasında çıkarıldıysa eğri bu sütunla (travers yer değiştirmesi) sürdürülür')}
        onchange={(e) => app.setInput('x2_col', e.currentTarget.value || null)}>
        {#if app.mixed('x2_col')}<option value={MIXED} disabled>{t('numuneye göre')}</option>{/if}
        <option value="">{t('yok')}</option>
        {#each app.file?.columns ?? [] as c}<option value={c}>{colName(c)}</option>{/each}
      </select>
    </Field>
    <Field label={t('Poisson ν')} error={errFor('nu')}>
      <!-- not type="number": the browser would write it in its own language, not the app's -->
      <NumberBox disabled={off} value={app.inputs.nu} onchange={(v) => { if (v !== null) app.setInput('nu', v); }} />
    </Field>
    <Field label={t('E sabit (GPa)')} mid error={errFor('E_fixed')}
      hint={app.inputs.E_fixed === null ? t('boş: otomatik bulunur') : t('Rp0,2 bu E ile bulunur')} quiet>
      <NumberBox placeholder={t('otomatik')} disabled={off} value={app.inputs.E_fixed}
        onchange={(v) => app.setInput('E_fixed', v)} />
    </Field>
    <Field label={t('Daralma Z (%)')} error={errFor('Z')} hint={t('koptuğu yerdeki')} quiet>
      <NumberBox placeholder={t('boş')} disabled={off} value={app.inputs.z_pct} onchange={(v) => app.setInput('z_pct', v)} />
    </Field>
    <p class="general" role={general ? 'alert' : undefined}>{general ?? ''}</p>
  </div>
  <SpecimenInfo {force} />
  {/if}
</header>

<style>
  .strip { padding: 14px 18px 6px; display: flex; flex-direction: column; gap: 12px; }
  .row { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 12px; }
  .inputs { align-items: flex-start; }
  .kind { font-size: 13px; color: var(--muted); }
  h1 { margin: 0 8px 0 0; font-size: 18px; }
  button { display: inline-flex; align-items: center; gap: 6px; }
  .title {
    display: inline-flex; align-items: center; gap: 6px; width: 96px;
    padding: 0 12px; border-radius: 999px; background: var(--field); color: var(--muted);
  }
  .title:focus-within { color: var(--accent-ink); box-shadow: 0 0 0 2px var(--tint); }
  .title input {
    flex: 1; min-width: 0; border: 0; background: transparent; padding: 6px 0;
    font-weight: 600; color: var(--ink); box-shadow: none; outline: none;
  }
  .title input::placeholder { color: var(--muted); font-weight: 500; }
  .chip {
    display: inline-flex; align-items: center; gap: 8px; max-width: 232px;
    padding: 6px 12px; border-radius: 999px; background: var(--tint); color: var(--accent-ink);
  }
  .name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 600; }
  .chip :global(svg) { flex: none; }
  /* clearing everything should not look as important as adding work */
  .quiet { background: transparent; color: var(--muted); padding-left: 8px; padding-right: 8px; }
  @media (hover: hover) and (pointer: fine) { .quiet:hover:not(:disabled) { background: var(--field); color: var(--ink); } }
  .seg { display: inline-flex; gap: 4px; padding: 3px; border-radius: 999px; background: var(--field); }
  .seg button { background: transparent; padding: 5px 14px; }
  .seg button.on { color: var(--tab-active-ink); }
  .fileerr { font-size: 12px; color: var(--warn); }
  .spacer { flex: 1; }
  .status { font-size: 12px; color: var(--muted); text-align: right; }
  .general { margin: 0; align-self: center; font-size: 12px; color: var(--warn); }
</style>
