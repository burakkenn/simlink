<script lang="ts">
  /** Top of the panel: the name of the work, which can be typed, and the file it comes from. */
  import { tip } from '../../lib/tip';
  import { t } from '../../lib/i18n.svelte';
  import { AVERAGE, material as app } from '../lib/store.svelte';

  const stats = $derived(app.result?.stats ?? null);
</script>

<div class="top">
  <input class="title" class:long={app.title.length > 17} class:longer={app.title.length > 27} value={app.title} placeholder={t('Malzemeye ad ver')} maxlength="60" aria-label={t('Çalışma adı')}
    use:tip={t('Çalışmanın adı: son çalışmalar listesinde ve kaydedilen dosyaların adında görünür')}
    oninput={(e) => app.setTitle(e.currentTarget.value)} />
  <div class="from">
    {#if app.table}
      <h2 class="hidden" tabindex="-1">{t('Tablodaki değerler')}</h2>
      <span>{t('Workbench tablosu')}: <span class="name">{app.table.name}</span></span>
    {:else if stats}
      <h2 tabindex="-1">{t('Ortalama ({n} numune)', { n: stats.n_specimens })}</h2>
    {:else}
      <h2 class="hidden" tabindex="-1">{t('Sonuçlar')}</h2>
      <span>{#if app.isAverage}{t('{n} numune', { n: app.specimens.length })}{:else}{t('Test dosyası')}: <span class="name">{app.file?.name}</span>{/if}</span>
    {/if}
    {#if app.multi && !app.isAverage}<button class="link" onclick={() => app.show(AVERAGE)}>{t('Ortalamaya dön')}</button>{/if}
    <span class="status" aria-live="polite">{app.busy ? t('Hesaplanıyor…') : ''}</span>
  </div>
</div>

<style>
  .top { position: relative; display: flex; flex-direction: column; gap: 4px; }
  /* a heading that can be typed over: the line comes with the pointer and the keyboard */
  .title { width: calc(100% + 12px); margin: 0 -6px; padding: 0 6px; border: 0; border-radius: 8px; background: none; font-size: 34px; font-weight: 800; letter-spacing: -0.035em; line-height: 1.25; text-overflow: ellipsis; }
  .title.long { font-size: 25px; line-height: 1.7; }
  .title.longer { font-size: 18px; line-height: 2.36; letter-spacing: -0.02em; }
  .title::placeholder { color: var(--muted); opacity: 1; }
  .title:hover { background: var(--field); }
  .title:focus { outline: 3px solid var(--ink); box-shadow: none; }
  .from { display: flex; flex-wrap: wrap; align-items: baseline; gap: 2px 14px; font-size: 16px; color: var(--muted); }
  .from > span { overflow-wrap: anywhere; }
  h2 { margin: 0; font-size: 16px; font-weight: 700; outline: none; }
  .hidden { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .status { margin-left: auto; font-size: 14px; }
  .status:empty { display: none; }
</style>
