<script lang="ts">
  import { segPill } from '../lib/segPill';
  import Icon from './Icon.svelte';
  import Field from './Field.svelte';
  import NumberBox from './NumberBox.svelte';
  import { app } from '../lib/store.svelte';
  import { column, rich, t, tr } from '../lib/i18n.svelte';
  import { fmt } from '../lib/format';
  import { isTensile } from '../lib/view';

  let picker: HTMLInputElement;
  const test = $derived(app.mat.source === 'test');
  const force = $derived(app.mat.mode === 'force_extension');
  const round = $derived(app.spec.shape === 'round');
  const area = $derived(round
    ? (app.spec.D ? (Math.PI * app.spec.D ** 2) / 4 : null)
    : (app.spec.width && app.spec.thickness ? app.spec.width * app.spec.thickness : null));
  const err = $derived(app.error && ['material', 'file'].includes(app.error.field) ? tr(app.error.message) : null);

  function picked() {
    const f = picker.files?.[0];
    if (f) void app.loadFile(f);
    picker.value = '';
  }
</script>

<section class="card pad">
  <div class="head">
    <h2>{t('Malzeme')}</h2>
    <div class="seg" role="group" aria-label={t('Malzeme kaynağı')} use:segPill={'button.on'}>
      <button class:on={test} onclick={() => app.setMat('source', 'test')}>{t('Çekme testi dosyası')}</button>
      <button class:on={!test} onclick={() => app.setMat('source', 'csv')}>{t('Workbench CSV tablosu')}</button>
    </div>
  </div>

  <div class="row">
    <button class="primary" onclick={() => picker.click()}><Icon name="upload" size={16} /> {t('Dosya yükle')}</button>
    {#if app.file}<span class="chip"><Icon name="file" size={16} /><span class="name">{app.file.name}</span></span>{/if}
    <input bind:this={picker} type="file" accept={test ? '.csv,.txt,.xlsx' : '.csv'} hidden onchange={picked} />
  </div>

  {#if test}
    <p class="hint">{t('MaterialFit\'in okuduğu ham çekme testi dosyası (CSV, TXT, Excel). Sertleşme tablosu, E ve test eğrisi buradan çıkar.')}</p>
  {:else}
    <p class="hint">{t('MaterialFit\'in "Workbench CSV" çıktısı.')} {isTensile(app.templateKey) ? t('Bu yolda test eğrisi olmadığı için karşılaştırma grafiği çizilmez.') : t('Sertleşme tablosu buradan gelir.')}</p>
  {/if}

  {#if app.file}
    <div class="row inputs">
      {#if test}
        <Field label={t('Veri türü')} wide>
          <select value={app.mat.mode} onchange={(e) => app.setMat('mode', e.currentTarget.value as any)}>
            <option value="force_extension">{t('Kuvvet–uzama')}</option>
            <option value="stress_strain">{t('Gerilme–gerinim')}</option>
          </select>
        </Field>
        <Field label={force ? t('Uzama (mm)') : t('Gerinim')} wide>
          <select value={app.mat.x_col} onchange={(e) => app.setMat('x_col', e.currentTarget.value)}>
            {#each app.file.columns as c}<option value={c}>{column(c)}</option>{/each}
          </select>
        </Field>
        <Field label={force ? t('Kuvvet (N)') : t('Gerilme (MPa)')} wide>
          <select value={app.mat.y_col} onchange={(e) => app.setMat('y_col', e.currentTarget.value)}>
            {#each app.file.columns as c}<option value={c}>{column(c)}</option>{/each}
          </select>
        </Field>
      {:else}
        <Field label="E (MPa)"><NumberBox value={app.mat.E} onchange={(v) => app.setMat('E', v)} /></Field>
      {/if}
      <Field label={t('Poisson ν')}><NumberBox value={app.mat.nu} onchange={(v) => v !== null && app.setMat('nu', v)} /></Field>
    </div>
  {/if}

  {#if app.file && test}
    <div class="spec">
      <div class="head">
        <h3>{t('Numune bilgisi')}</h3>
        <span class="shape-lbl">{t('Testteki şekil')}</span>
        <div class="seg" role="group" aria-label={t('Numune şekli')} use:segPill={'button.on'}>
          <button class:on={round} onclick={() => app.setSpec('shape', 'round')}>{t('Yuvarlak')}</button>
          <button class:on={!round} onclick={() => app.setSpec('shape', 'flat')}>{t('Yassı')}</button>
        </div>
      </div>
      <div class="row inputs">
        {#if round}
          <Field label={t('Çap D (mm)')}><NumberBox value={app.spec.D} onchange={(v) => app.setSpec('D', v)} /></Field>
        {:else}
          <Field label={t('Genişlik (mm)')}><NumberBox value={app.spec.width} onchange={(v) => app.setSpec('width', v)} /></Field>
          <Field label={t('Kalınlık (mm)')}><NumberBox value={app.spec.thickness} onchange={(v) => app.setSpec('thickness', v)} /></Field>
        {/if}
        <Field label={t('Kesit A₀ (mm²)')}><span class="calc mono">{area ? fmt(area) : '—'}</span></Field>
        <Field label={t('Ölçü boyu L₀ (mm)')} wide><NumberBox value={app.spec.L0} onchange={(v) => app.setSpec('L0', v)} /></Field>
      </div>
      <details>
        <summary>{t('Diğer ölçüler (isteğe bağlı)')}</summary>
        <div class="row inputs">
          <Field label={t('İnce bölge Lc (mm)')}><NumberBox value={app.spec.Lc} onchange={(v) => app.setSpec('Lc', v)} /></Field>
          <Field label={t('Geçiş R (mm)')}><NumberBox value={app.spec.R} onchange={(v) => app.setSpec('R', v)} /></Field>
          <Field label={round ? t('Tutucu çapı Dg (mm)') : t('Tutucu genişliği (mm)')}><NumberBox value={app.spec.Dg} onchange={(v) => app.setSpec('Dg', v)} /></Field>
        </div>
      </details>
      <p class="hint">{force ? t('Buraya girdiklerin şablon kutularına kendiliğinden geçer; A₀ ve L₀ kuvvet–uzamayı gerilme–gerinime çevirmek için de kullanılır.')
        : t('Buraya girdiklerin şablon kutularına kendiliğinden geçer.')}</p>
    </div>
  {/if}

  {#if err}
    <p class="msg bad" role="alert">{err}</p>
  {:else if app.material}
    <p class="msg ok"><Icon name="check" size={16} />
      {@html rich(t('Malzeme hazır: E = `{E}` GPa, akma ≈ `{s}` MPa',
        { E: fmt(app.material.E / 1000), s: fmt(Math.round(app.material.yield_stress)) }))}
      <span class="src">({tr(app.material.source)})</span></p>
  {:else if !app.file}
    <p class="msg">{t('Bir dosya yükle.')}</p>
  {/if}
</section>

<style>
  .pad { padding: 16px 18px; display: flex; flex-direction: column; gap: 10px; }
  .head { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 16px; }
  h2 { margin: 0; font-size: 15px; }
  .row { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 12px; }
  .inputs { align-items: flex-start; }
  button { display: inline-flex; align-items: center; gap: 6px; }
  .seg { display: inline-flex; gap: 4px; padding: 3px; border-radius: 999px; background: var(--field); }
  .seg button { background: transparent; padding: 5px 14px; }
  .seg button.on { color: var(--tab-active-ink); } /* the sliding pill (lib/segPill.ts) is the dark box */
  .chip { display: inline-flex; align-items: center; gap: 8px; max-width: 320px; padding: 6px 12px;
    border-radius: 999px; background: var(--tint); color: var(--accent-ink); }
  .name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 600; }
  .hint { margin: 0; font-size: 12px; color: var(--muted); }
  .msg { margin: 0; display: flex; align-items: center; gap: 6px; flex-wrap: wrap; font-size: 13px; color: var(--muted); }
  .msg.ok { color: var(--ink); }
  .msg.ok :global(svg) { color: var(--ok); }
  .msg.bad { color: var(--bad); }
  .src { color: var(--muted); }
  .spec { display: flex; flex-direction: column; gap: 8px; border-top: 1px solid var(--line); padding-top: 10px; }
  h3 { margin: 0; font-size: 13px; }
  .shape-lbl { font-size: 12px; color: var(--muted); margin-right: -8px; }
  .calc { display: block; padding: 7px 0; color: var(--muted); }
  summary { cursor: pointer; font-size: 12px; font-weight: 600; color: var(--accent-ink); margin-bottom: 6px; }
</style>
