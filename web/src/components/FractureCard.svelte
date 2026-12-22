<script lang="ts">
  import { segPill } from '../lib/segPill';
  import { symHtml, symInHtml } from '../lib/sym';
  import type { CaseRow } from '../lib/api';
  import { app } from '../lib/store.svelte';
  import { rich, t, tr } from '../lib/i18n.svelte';
  import { fmt } from '../lib/format';
  import { rowError } from '../lib/mainSizes';
  import { caseLabel, isTensile, solved } from '../lib/view';
  import Field from './Field.svelte';
  import NumberBox from './NumberBox.svelte';

  /** settings: false shows only what the last run found */
  let { rows, settings = true }: { rows: CaseRow[]; settings?: boolean } = $props();

  const MODES = [['off', 'Kapalı'], ['test', 'Testten bul'], ['manual', 'Elle gir']] as const;
  const mode = $derived(app.frac.mode);
  const done = $derived(app.job?.template === app.templateKey ? app.job?.fracture ?? null : null);
  const ok = $derived(done ? solved(rows) : []);
  const found = $derived(done?.mode === 'test' ? ok.find((r) => r.outputs.eps_f != null) ?? null : null);
  const L0 = $derived(isTensile(app.templateKey) ? ok[0]?.params.L0 ?? 1 : 1); // smooth tests are in strain
  const testDl = $derived((done?.tests ?? []).map((t) => t[0] * L0));
  const range = $derived(testDl.length ? [Math.min(...testDl), Math.max(...testDl)] : null);
  const pre = (r: CaseRow) => (rows.length > 1 ? `${caseLabel(rows, rows.indexOf(r))}: ` : '');

  const err = $derived(settings ? rowError('crack', app) : null);

  const limit = $derived(found ? Number((found.outputs.eps_f as number).toPrecision(4)) : null);
  const inUse = $derived(limit !== null && mode === 'manual' && app.frac.eps === limit);
  function use() {
    app.frac = { mode: 'manual', eps: limit };
  }
</script>

<div class="content">
  {#if settings}
  <p class="small">{@html symInHtml(rich(t('Ölçüt: modeldeki en büyük eşdeğer plastik gerinim malzemenin sınırına (ε_f) ulaşınca çatlak başlar. SimLink çatlağın **nerede** ve **hangi uzamada** başladığını tahmin eder; çatlağın ilerlemesi modellenmez.')))}</p>
  <div class="seg" role="group" aria-label={t('Çatlak başlangıcı')} use:segPill={'button.on'}>
    {#each MODES as [k, label]}
      <button class:on={mode === k} aria-pressed={mode === k} disabled={app.busy} onclick={() => (app.frac = { ...app.frac, mode: k })}>{t(label)}</button>
    {/each}
  </div>
  {#if mode === 'test'}
    <p class="small">{@html symHtml(t('Çöz deyince numune testteki tahmini kopma uzamasına kadar çekilir ve sınır (ε_f) oradan okunur. Testin kopmaya kadar gitmesi gerekir.'))}{#if isTensile(app.templateKey)}{' '}{t('Önce ters çözümle boyun sonrası eğriyi bulup uygularsan daha doğru olur.')}{/if}</p>
  {:else if mode === 'manual'}
    <Field label={t('Kritik eşdeğer plastik gerinim ε_f [-]')} wide>
      <NumberBox value={app.frac.eps} onchange={(v) => (app.frac = { ...app.frac, eps: v })} />
    </Field>
    <p class="small">{t('Çöz deyince numune bu sınıra ulaşana kadar çekilir. Sınır her yerde aynı tek sayıdır; testten çok farklı bir çentikte tahmin kabadır.')}</p>
  {/if}

  {#if err}<p class="err" role="alert">{@html symHtml(err)}</p>{/if}
  {#if app.templateKey === 'notched' && mode !== 'off'}
    <p class="small">{t('Yer, eşdeğer plastik gerinimin en büyük olduğu noktadır. Gerçek çatlak çentikli numunede çoğu zaman içeride başlar; yere temkinli bak.')}</p>
  {/if}
  {/if}

  {#if !settings && !done}<p>{t('Bu çözümde çatlak başlangıcı hesaplanmadı. Hesaplamak için ölçülere dön, "Çatlak başlangıcı" satırını aç ve yeniden Çöz.')}</p>{/if}
  {#if !settings && done && !ok.length}<p>{t('Bu çözümde değerlendirilecek bir eğri yok.')}</p>{/if}
  {#if done && ok.length}
    <div class="res" class:line={settings}>
      {#if found}
        <p>{@html symInHtml(rich(t('Testten tahmin edilen sınır: **`ε_f = {e}`**', { e: fmt(found.outputs.eps_f) })))}
          {#if found.outputs.eps_f_min != null && found.outputs.eps_f_max != null}<span class="muted">{t('(testlere göre {a}–{b})', { a: fmt(found.outputs.eps_f_min), b: fmt(found.outputs.eps_f_max) })}</span>{/if}
          {#if found.outputs.crack_place}{@html symInHtml(rich(t('· yer: **{yer}**', { yer: tr(found.outputs.crack_place) })))}{/if}</p>
        <button class="use" onclick={use}>{t('Bu değeri kullan')}</button>
        <p class="used" role="status">{#if inUse}{@html symInHtml(rich(t('Şimdi kullanılan sınır: **`ε_f = {e}`**', { e: fmt(limit) })))}{/if}</p>
        <p class="small">{t('Sonra ölçüleri değiştirip Çöz: testi olmayan numunenin nerede çatlayacağını görürsün.')}</p>
      {:else if done.mode === 'test'}
        <p>{ok.some((r) => r.outputs.eps_max === 0) ? t('Eşdeğer plastik gerinim okunamadı; çatlak başlangıcı değerlendirilemedi.')
          : t('Çözüm testteki tahmini kopma uzamasına ulaşamadı; sınır bulunamadı.')}</p>
      {:else}
        {#each ok as r}
          {#if r.outputs.crack_dl != null}
            <p>{pre(r)}<span class="x">✕</span> {@html symInHtml(rich(t('**Çatlak başlangıcı:** uzama **`{u}`** mm, kuvvet **`{F}`** kN', { u: fmt(r.outputs.crack_dl), F: fmt(r.outputs.crack_F / 1000) })))}{#if r.outputs.crack_place}{' '}{@html symInHtml(rich(t('· yer: **{yer}**', { yer: tr(r.outputs.crack_place) })))}{/if}
              {#if r.outputs.crack_diff_pct != null}<span class="muted">{t('· uzama, testlerdeki ortalama tahmini kopma uzamasından %{v} farklı', { v: fmt(r.outputs.crack_diff_pct) })}</span>{/if}</p>
          {:else if r.outputs.eps_max === 0}
            <p>{pre(r)}{t('Eşdeğer plastik gerinim okunamadı; çatlak başlangıcı değerlendirilemedi.')}</p>
          {:else}
            <p>{pre(r)}{@html symInHtml(rich(t('Sınıra (ε_f = {e}) ulaşılamadı; ulaşılan en büyük değer **`{m}`**.', { e: fmt(done.eps_f), m: fmt(r.outputs.eps_max) })))}</p>
          {/if}
        {/each}
      {/if}
      {#if range}<p>○ <b>{t('Testlerde tahmini kopma:')}</b> <span class="mono">{range[0] === range[1] ? fmt(range[0]) : `${fmt(range[0])}–${fmt(range[1])}`}</span> mm
        <span class="muted">{t('(yalnızca testin ölçüsü bununla aynıysa karşılaştır)')}</span></p>
        <p class="small">{app.templateKey === 'notched' ? t('Kuvvetin hâlâ tepe değerinin en az %90\'ı olduğu son nokta alınır.')
          : t('Kuvvetteki ilk ani düşüşten önceki son nokta alınır; düşüş yoksa kaydın sonu. Uzama, modelin L₀ değeriyle hesaplanır.')}</p>{/if}
    </div>
  {/if}
</div>

<style>
  .content { display: flex; flex-direction: column; gap: 12px; }
  p { margin: 0; font-size: 13px; }
  .err { color: var(--bad); line-height: 1.4; }
  .used:empty { display: none; }
  .small { font-size: 12px; color: var(--muted); }
  .small b { color: var(--ink); }
  .muted { color: var(--muted); }
  .seg { display: inline-flex; gap: 4px; padding: 3px; border-radius: 999px; background: var(--field); align-self: flex-start; }
  .seg button { background: transparent; padding: 5px 14px; }
  .seg button.on { color: var(--tab-active-ink); } /* the sliding pill (lib/segPill.ts) is the dark box */
  .res.line { border-top: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); padding-top: 12px; }
  .res { display: flex; flex-direction: column; gap: 8px; }
  .use { align-self: flex-start; background: var(--tint); color: var(--accent-ink); }
  .x { color: var(--crack); font-weight: 700; }
</style>
