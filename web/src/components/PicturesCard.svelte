<script lang="ts">
  /** The picture ANSYS drew, where the 3D cannot be shown. It is always of the case and the kind that are chosen. */
  import { tip } from '../lib/tip';
  import Dialog from './Dialog.svelte';
  import { app } from '../lib/store.svelte';
  import { lang, t } from '../lib/i18n.svelte';
  import { PICTURE_LABELS, caseLabel, pictureUrl } from '../lib/view';

  let big = $state(false);
  const row = $derived(app.look.row);
  const name = $derived(row?.pictures?.[app.look.kind]);
  const src = $derived(name ? pictureUrl(app.job?.folder ?? '', name, row?.mesh_level, lang()) : '');
  const alt = $derived(name ? `${t(PICTURE_LABELS[app.look.kind])} — ${caseLabel(app.rows, app.look.i)}` : '');
</script>

{#if src}
  <button class="pic" use:tip={t('Büyüt')} aria-label={t('Görüntüyü büyüt')} onclick={() => (big = true)}><img {src} {alt} /></button>
  <p>{t('Seçilen ağın çözümü. Görüntüler çalışma klasörüne de kaydedildi; tıklayınca büyür.')}{' '}{app.templateKey === 'plate' ? t('Yer değiştirme görüntüsünde şekil değişimi büyütülerek çizilir; renkler gerçek değerlerdir.')
    : t('Görüntüler, eğrinin son noktasına denk gelen kayıtlı çözüm adımını gösterir; bu adım eğrinin sonundan biraz ileride olabilir.')}</p>
  {#if big}<Dialog label={alt} onclose={() => (big = false)}><img class="full" {src} {alt} /></Dialog>{/if}
{/if}

<style>
  .pic { display: block; min-height: 0; max-width: 100%; padding: 0; border-radius: 8px; background: #fff; cursor: zoom-in; overflow: hidden; }
  .pic img { display: block; max-width: 100%; max-height: 100%; object-fit: contain; }
  .full { display: block; width: 100%; height: auto; border-radius: 8px; background: #fff; }
  p { margin: 0; font-size: 13px; color: var(--muted); }
</style>
