<script lang="ts">
  import { tip } from '../lib/tip';
  import { segPill } from '../lib/segPill';
  import type { CaseRow } from '../lib/api';
  import { app } from '../lib/store.svelte';
  import { lang, t } from '../lib/i18n.svelte';
  import { PICTURE_LABELS, caseLabel, pictureUrl } from '../lib/view';

  let { rows }: { rows: CaseRow[] } = $props();

  const has = (r: CaseRow) => Object.keys(r.pictures ?? {}).length > 0;
  const folder = $derived(app.job?.folder ?? '');
  let chosen = $state<number | null>(null);
  let kind = $state('vonmises');
  let big = $state(false);

  // a new run (or a row that lost its pictures) falls back to the first case that has some
  const idx = $derived(chosen !== null && rows[chosen] && has(rows[chosen]) ? chosen : rows.findIndex(has));
  const pics = $derived(idx >= 0 ? rows[idx].pictures ?? {} : {});
  const kinds = $derived(Object.keys(PICTURE_LABELS).filter((k) => k in pics));
  const shown = $derived(kinds.includes(kind) ? kind : kinds[0]);
  const src = $derived(shown ? pictureUrl(folder, pics[shown], rows[idx].mesh_level, lang()) : '');
  const alt = $derived(shown ? `${t(PICTURE_LABELS[shown])} — ${caseLabel(rows, idx)}` : '');

  $effect(() => {
    void folder;
    chosen = null; // new run: start again from its first case
  });

  function onKey(e: KeyboardEvent) {
    if (big && e.key === 'Escape') big = false;
  }
</script>

<svelte:window onkeydown={onKey} />

<section class="card pad">
  <div class="head">
    <h2>{t('Görüntüler')}</h2>
    <select aria-label={t('Durum')} value={idx} onchange={(e) => (chosen = Number(e.currentTarget.value))}>
      {#each rows as r, i (i)}
        <option value={i} disabled={!has(r)}>{caseLabel(rows, i)}{has(r) ? '' : ' ' + t('(görüntü yok)')}</option>
      {/each}
    </select>
  </div>
  <div class="seg" role="group" aria-label={t('Görüntü türü')} use:segPill={'button.on'}>
    {#each kinds as k (k)}
      <button class:on={k === shown} aria-pressed={k === shown} onclick={() => (kind = k)}>{t(PICTURE_LABELS[k])}</button>
    {/each}
  </div>
  {#if src}
    <button class="pic" use:tip={t('Büyüt')} aria-label={t('Görüntüyü büyüt')} onclick={() => (big = true)}><img {src} {alt} /></button>
    <p class="small">{t('Seçilen ağın çözümü. Görüntüler çalışma klasörüne de kaydedildi; tıklayınca büyür.')}{' '}{app.templateKey === 'plate' ? t('Yer değiştirme görüntüsünde şekil değişimi büyütülerek çizilir; renkler gerçek değerlerdir.')
      : t('Görüntüler, eğrinin son noktasına denk gelen kayıtlı çözüm adımını gösterir; bu adım eğrinin sonundan biraz ileride olabilir.')}</p>
  {/if}
</section>

{#if big && src}
  <div class="overlay" role="dialog" aria-modal="true" aria-label={alt} tabindex="-1"
       onclick={() => (big = false)} onkeydown={onKey}>
    <img {src} {alt} />
  </div>
{/if}

<style>
  .pad { padding: 16px 18px; display: flex; flex-direction: column; gap: 10px; }
  .head { display: flex; align-items: center; gap: 12px; }
  h2 { margin: 0; font-size: 15px; flex: 1; }
  select { max-width: 60%; }
  .seg { display: inline-flex; align-self: flex-start; flex-wrap: wrap; gap: 4px; padding: 3px; border-radius: 999px; background: var(--field); }
  .seg button { background: transparent; padding: 5px 14px; }
  .seg button.on { color: var(--tab-active-ink); } /* the sliding pill (lib/segPill.ts) is the dark box */
  .pic { padding: 0; border-radius: 8px; background: #fff; cursor: zoom-in; overflow: hidden; }
  .pic img { display: block; width: 100%; height: auto; }
  .small { margin: 0; font-size: 12px; color: var(--muted); }
  .overlay { position: fixed; inset: 0; z-index: 50; display: grid; place-items: center; padding: 24px;
             background: rgb(0 0 0 / 0.7); cursor: zoom-out; }
  .overlay img { max-width: 100%; max-height: 100%; background: #fff; border-radius: 8px; }
</style>
