<script lang="ts">
  /** Holes, roundings and flat faces of the part given other sizes. The file itself never changes. */
  import { onMount } from 'svelte';
  import NumberBox from '../components/NumberBox.svelte';
  import { saveStep } from '../lib/save';
  import { t, tr } from '../lib/i18n.svelte';
  import { stepBlob } from './api';
  import RangeBox from './RangeBox.svelte';
  import { size, sizeText } from './sizes.svelte';
  import { part } from './store.svelte';
  import { massText } from './words';

  const s = part.sizing;
  const item = $derived(s.item);
  const low = $derived(Math.min(s.reach?.low ?? s.value, s.value)), high = $derived(Math.max(s.reach?.high ?? s.value, s.value));
  const step = $derived(high - low > 15 ? 0.5 : high - low > 2 ? 0.1 : Math.max((high - low) / 50, 1e-4));
  const full = $derived(high > low ? (100 * (s.value - low)) / (high - low) : 0);
  let saving = $state(false), said = $state<{ text: string; bad: boolean } | null>(null);
  onMount(() => { void s.open(); });

  /** a range goes with the faces it is for */
  function all(on: boolean) {
    const mine = !!part.range.box && !!s.key && part.range.box.keys.includes(s.key);
    s.setAll(on);
    if (mine) part.range.set({ keys: s.keys });
  }
  async function save() {
    saving = true;
    said = null;
    try {
      const name = `${part.view!.name.replace(/\.(step|stp)$/i, '')}-${t('yeni')}.step`;
      const at = await saveStep(name, () => stepBlob(part.view!.id, s.put));
      said = at ? { text: t('Kaydedildi: {ad}', { ad: at }), bad: false } : null;
    } catch (e) {
      said = { text: tr((e as Error).message), bad: true };
    }
    saving = false;
  }
</script>

<section class="screen" aria-label={t('Ölçüler')}>
  <div class="nav"><button class="word" onclick={() => part.go('setup')}>‹ {t('Kendi parçan')}</button></div>
  <h2 tabindex="-1">{t('Ölçüler')}</h2>
  <p class="small">{t('Değiştireceğin yere dokun: delik, yuvarlatma, düz yüzey ya da turuncu kenar çizgisi.')}</p>
  {#if item}
    <div class="now">
      <div class="top"><b>{item.name}</b>
        <span class="num"><NumberBox label={item.name} value={Number(s.value.toFixed(3))} onchange={(v) => { if (v !== null) s.set(v); }} /><span>mm</span></span></div>
      <input class="slide" type="range" {step} min={low} max={high} disabled={!s.reach} aria-label={item.name} aria-valuetext={sizeText(item.what, s.value)} value={s.value} style:--p={`${full}%`}
        oninput={(e) => s.set(Number(Number(e.currentTarget.value).toFixed(4)))} />
      <p class="small">{item.what === 'move' ? t('Yüzey kayar: artı dışarı, eksi içeri.') : item.what === 'across' ? t('Dosyada Ø{v}.', { v: size(item.base) }) : item.base ? t('Dosyada R{v}. Sıfır yaparsan köşe keskin kalır.', { v: size(item.base) }) : t('Dosyada keskin.')}</p>
      {#if s.like.length > 1}<div class="two" role="group" aria-label={t('Aynı ölçüdekiler')}>
        <button class="word" class:on={s.all} aria-pressed={s.all} onclick={() => all(true)}>{t('Aynı {n} tanesi', { n: s.like.length })}</button>
        <button class="word" class:on={!s.all} aria-pressed={!s.all} onclick={() => all(false)}>{t('Yalnız bu')}</button></div>{/if}
      <RangeBox />
    </div>
  {/if}
  {#if s.error}<p class="err" role="alert">{tr(s.error)}</p>{/if}
  <h3>{t('Değişiklikler')}</h3>
  {#if part.range.box}{@const r = part.range}
    <ul><li><button class="who" onclick={() => s.pick(r.box!.keys[0], r.all(r.box!.keys[0]))}><b>{r.name}</b><small>{r.steps.length ? t('{aralık}, {n} ölçü çözülecek', { aralık: r.span, n: r.steps.length }) : t('Aralık eksik')}</small></button>
      <button class="x" aria-label={t('{ad}: aralığı kaldır', { ad: r.name })} onclick={() => r.clear()}>×</button></li></ul>
  {/if}
  {#if s.changes.length}
    <ul>{#each s.changes as c (c.keys[0])}<li><button class="who" onclick={() => s.pick(c.keys[0])}><b>{c.name}</b><small>{c.text}</small></button>
      <button class="x" aria-label={t('{ad}: geri al', { ad: c.name })} onclick={() => s.undo(c.keys)}>×</button></li>{/each}</ul>
    <p class="small">{#if part.mass && part.fileMass}{t('Kütle {a} → {b}.', { a: massText(part.fileMass), b: massText(part.mass) })}{' '}{/if}{t('Silik görünen, dosyadaki hâli.')}</p>
    <div class="acts"><button class="word" onclick={() => part.undoAllSizes()}>{t('Hepsini geri al')}</button><button class="word" disabled={saving || s.busy} onclick={save}>{t('STEP olarak kaydet')}</button></div>
    {#if said}<p class={said.bad ? 'err' : 'small'} role="status">{said.text}</p>{/if}
  {:else if !part.range.box}<p class="small">{t('Parça dosyadaki gibi.')}</p>{/if}
  <p class="small">{t('Kendi dosyan değişmez. Ölçü değişince parçayı yeniden çözmen gerekir.')}</p>
</section>

<style>
  h3 { margin: 10px 0 -6px; font-size: 20px; font-weight: 800; letter-spacing: -0.02em; }
  .now { padding: 10px 0; border-block: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); }
  .top { display: flex; flex-wrap: wrap; align-items: baseline; gap: 0 10px; }
  b { font-size: 16px; font-weight: 700; }
  .num { display: inline-flex; align-items: baseline; gap: 5px; margin-left: auto; font-size: 16px; font-weight: 700; }
  .num :global(input) { width: 5.2em; padding: 1px 6px; border: 0; border-bottom: 1px solid var(--muted); border-radius: 6px 6px 0 0; background: none; font-family: var(--font-ui); font-weight: 800; font-variant-numeric: tabular-nums; text-align: right; }
  .slide { width: 100%; }
  .two, .acts { display: flex; gap: 26px; }
  ul { margin: 0; padding: 0; list-style: none; }
  li { display: grid; grid-template-columns: 1fr 44px; align-items: center; border-bottom: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); }
  .who { display: grid; min-height: 48px; padding: 4px 0; border-radius: 0; background: none; text-align: left; }
  .who:hover:not(:disabled) { background: none; }
  small { font-size: 14px; color: var(--muted); font-variant-numeric: tabular-nums; }
  .x { min-height: 44px; padding: 0; background: none; font-size: 22px; color: var(--muted); }
</style>
