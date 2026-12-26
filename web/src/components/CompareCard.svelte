<script lang="ts">
  import { symInHtml } from '../lib/sym';
  import Icon from './Icon.svelte';
  import Field from './Field.svelte';
  import NumberBox from './NumberBox.svelte';
  import { app } from '../lib/store.svelte';
  import { column, rich, t } from '../lib/i18n.svelte';
  import { fmt } from '../lib/format';
  import { fileError } from '../lib/view';

  let picker: HTMLInputElement;
  const cols = $derived(app.cmp.files[0]?.columns ?? []);
  const err = $derived(app.error && app.error.field === 'compare' ? fileError(app.error.message) : null);
  const peaks = $derived(app.cmpCurves.map((c) => Math.max(...c.points.map((p) => p[1])) / 1000));

  async function picked() {
    for (const f of Array.from(picker.files ?? [])) await app.addCompareFile(f);
    picker.value = '';
  }
</script>

<div class="content">
  <p class="hint">{t('Çentikli numunenin kuvvet–uzama eğrisi. ANSYS sonucunun üstüne çizilir. Birden fazla dosya yükleyebilirsin. Sütun adında parantez içinde birim varsa (ör. [kN], [in]) N ve mm\'ye çevrilir; yoksa değerler N ve mm sayılır.')}</p>

  <div class="row">
    <button class="up" onclick={() => picker.click()}><Icon name="upload" size={16} /> {t('Test eğrisi yükle')}</button>
    {#each app.cmp.files as f, i (f.file_id)}
      <span class="chip"><Icon name="file" size={16} /><span class="name">{f.name}</span>
        <button class="x" aria-label={t('{ad} dosyasını kaldır', { ad: f.name })} onclick={() => app.removeCompareFile(i)}>×</button></span>
    {/each}
    <input bind:this={picker} type="file" accept=".csv,.txt,.xlsx" multiple hidden onchange={picked} />
  </div>

  {#if app.cmp.files.length}
    <div class="row inputs">
      <Field label={t('Uzama (mm)')} wide>
        <select value={app.cmp.x_col} onchange={(e) => app.setCmp('x_col', e.currentTarget.value)}>
          {#each cols as c}<option value={c}>{column(c)}</option>{/each}
        </select>
      </Field>
      <Field label={t('Kuvvet (N)')} wide>
        <select value={app.cmp.y_col} onchange={(e) => app.setCmp('y_col', e.currentTarget.value)}>
          {#each cols as c}<option value={c}>{column(c)}</option>{/each}
        </select>
      </Field>
    </div>
  {/if}

  <div class="spec">
    <h3>{t('Çentikli numunenin ölçüleri')}</h3>
    <div class="sizes">
      <svg width="330" height="110" viewBox="0 0 330 110" role="img" aria-label={t('Çentikli numune: dış çap D, çentik dibi çapı d, çentik yarıçapı r, ekstensometre boyu')}>
        <path d="M10 25 H140 A25 25 0 0 0 190 25 H320 V85 H190 A25 25 0 0 0 140 85 H10 Z" class="body" />
        <line x1="30" y1="25" x2="30" y2="85" class="dim" /><text x="36" y="59" class="dimt">D</text>
        <line x1="165" y1="50" x2="165" y2="60" class="dim" /><text x="172" y="59" class="dimt">d</text>
        <line x1="165" y1="25" x2="183" y2="8" class="dim2" /><text x="186" y="12" class="dimt2">r</text>
        <line x1="120" y1="100" x2="210" y2="100" class="dim3" /><line x1="120" y1="94" x2="120" y2="106" class="dim3" />
        <line x1="210" y1="94" x2="210" y2="106" class="dim3" /><text x="216" y="104" class="dimt3">{t('ekstensometre boyu')}</text>
      </svg>
      <div class="row inputs">
        <Field label={t('Dış çap D (mm)')} wide><NumberBox value={app.cmp.notch.D} onchange={(v) => app.setNotch('D', v)} /></Field>
        <Field label={t('Çentik dibi çapı d (mm)')} wide><NumberBox value={app.cmp.notch.d} onchange={(v) => app.setNotch('d', v)} /></Field>
        <Field label={t('Çentik yarıçapı r (mm)')} wide><NumberBox value={app.cmp.notch.r} onchange={(v) => app.setNotch('r', v)} /></Field>
        <Field label={t('Ekstensometre boyu (mm)')} wide><NumberBox value={app.cmp.notch.Le} onchange={(v) => app.setNotch('Le', v)} /></Field>
      </div>
    </div>
    <p class="hint">{t('Buraya girdiklerin numunenin ölçülerine kendiliğinden geçer; "Çekme miktarı" test eğrilerinden gelir.')}</p>
  </div>

  {#if err}
    <p class="msg bad" role="alert">{err}</p>
  {:else if app.cmpCurves.length}
    <p class="msg ok"><Icon name="check" size={16} /> {@html symInHtml(rich(t('{n} test eğrisi okundu; tepe kuvvetleri `{a}–{b}` kN',
      { n: app.cmpCurves.length, a: fmt(Math.min(...peaks)), b: fmt(Math.max(...peaks)) })))}</p>
  {/if}
</div>

<style>
  .content { display: flex; flex-direction: column; gap: 10px; }
  .up { background: var(--ink); color: var(--bg); font-weight: 700; }
  .up:hover:not(:disabled) { background: color-mix(in srgb, var(--ink) 86%, var(--bg)); }
  h3 { margin: 0; font-size: 13px; }
  .row { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 12px; }
  .inputs { align-items: flex-start; }
  button { display: inline-flex; align-items: center; gap: 6px; }
  .chip { display: inline-flex; align-items: center; gap: 8px; max-width: 320px; padding: 6px 6px 6px 12px;
    border-radius: 999px; background: var(--tint); color: var(--accent-ink); }
  .name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 600; }
  .x { background: transparent; color: var(--accent-ink); padding: 0 8px; font-size: 16px; line-height: 1; }
  .hint { margin: 0; font-size: 12px; color: var(--muted); }
  .spec { display: flex; flex-direction: column; gap: 8px; border-top: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); padding-top: 10px; }
  .sizes svg { max-width: 100%; }
  .sizes { display: flex; flex-wrap: wrap; align-items: center; gap: 12px 24px; }
  .body { fill: var(--card); stroke: var(--muted); stroke-width: 1.4; }
  .dim { stroke: var(--accent-ink); stroke-width: 1.3; }
  .dim2 { stroke: var(--series-2); stroke-width: 1.2; }
  .dim3 { stroke: var(--series-3); stroke-width: 1.3; }
  .dimt { fill: var(--accent-ink); font-size: 12px; font-weight: 600; }
  .dimt2 { fill: var(--warn); font-size: 12px; font-weight: 600; }
  .dimt3 { fill: var(--series-3); font-size: 12px; font-weight: 600; }
  .msg { margin: 0; display: flex; align-items: center; gap: 6px; flex-wrap: wrap; font-size: 13px; color: var(--muted); }
  .msg.ok { color: var(--ink); }
  .msg.ok :global(svg) { color: var(--ok); }
  .msg.bad { color: var(--bad); }
</style>
