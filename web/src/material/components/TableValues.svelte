<script lang="ts">
  import { symHtml } from '../../lib/sym';
  import { t } from '../../lib/i18n.svelte';
  import { material as app } from '../lib/store.svelte';
  import { exact } from '../lib/format';

  /** Only what the table itself says: nothing is calculated from it. */
  const rows = $derived(app.table?.rows ?? []);
  const last = $derived(rows[rows.length - 1]);
  const mpa = (v: number) => exact(Math.round(v * 10) / 10);
</script>

{#if last}
  <div class="values">
    <h2>{t('Tablodaki değerler')}</h2>
    <div class="row"><span class="label">{t('Akma (ilk satır)')}</span><span class="val mono">{mpa(rows[0][1])}<small>MPa</small></span></div>
    <div class="row"><span class="label">{t('Son gerilme')}</span><span class="val mono">{mpa(last[1])}<small>MPa</small></span></div>
    <div class="row"><span class="label">{@html symHtml(t('Son εp'))}</span><span class="val mono">{exact(last[0])}</span></div>
    <div class="row"><span class="label">{t('Satır sayısı')}</span><span class="val mono">{rows.length}</span></div>
    <p class="note">{@html symHtml(t('Test eğrisi olmadığı için Rp0,2 ve UTS hesaplanmaz, simülasyonda karşılaştırma eğrisi çizilmez.'))}</p>
  </div>
{/if}

<style>
  .values { padding: 16px 18px; }
  h2 { margin: 0 0 8px; font-size: 14px; color: var(--muted); font-weight: 600; }
  .row { display: flex; justify-content: space-between; align-items: center; min-height: 34px; }
  .label { color: var(--muted); }
  .val { font-size: 16px; font-weight: 600; white-space: nowrap; }
  .val small { margin-left: 4px; font-size: 12px; font-weight: 400; color: var(--muted); }
  .note { margin: 6px 0 0; font-size: 12px; line-height: 1.4; color: var(--muted); }
</style>
