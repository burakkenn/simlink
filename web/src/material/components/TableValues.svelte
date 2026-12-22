<script lang="ts">
  import { symHtml } from '../../lib/sym';
  import { t } from '../../lib/i18n.svelte';
  import { material as app } from '../lib/store.svelte';
  import { exact } from '../lib/format';
  import NumberBox from './NumberBox.svelte';

  /** What the table itself says (nothing is calculated from it) and E, which it does not hold. */
  const rows = $derived(app.table?.rows ?? []);
  const last = $derived(rows[rows.length - 1]);
  const mpa = (v: number) => exact(Math.round(v * 10) / 10);
</script>

{#if last}
  <div class="values">
    <label class="row field"><span class="label">E (GPa) <small>{t('tabloda yazmaz, sen gir')}</small></span>
      <span class="box" class:missing={app.tableE === null}><NumberBox value={app.tableE} onchange={(v) => app.setTableE(v)} /></span></label>
    <div class="row"><span class="label">{t('Akma (ilk satır)')}</span><span class="val">{mpa(rows[0][1])}<small>MPa</small></span></div>
    <div class="row"><span class="label">{t('Son gerilme')}</span><span class="val">{mpa(last[1])}<small>MPa</small></span></div>
    <div class="row"><span class="label">{@html symHtml(t('Son εp'))}</span><span class="val">{exact(last[0])}</span></div>
    <div class="row"><span class="label">{t('Satır sayısı')}</span><span class="val">{rows.length}</span></div>
    <p class="note">{@html symHtml(t('Test eğrisi olmadığı için Rp0,2 ve UTS hesaplanmaz, simülasyonda karşılaştırma eğrisi çizilmez.'))}</p>
  </div>
{/if}

<style>
  .values { display: flex; flex-direction: column; }
  .row { display: flex; justify-content: space-between; align-items: center; gap: 12px; min-height: 44px; padding: 0 2px;
    border-top: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); font-size: 16px; }
  .label { font-weight: 600; }
  .label small { margin-left: 6px; font-size: 14px; font-weight: 500; color: var(--muted); }
  .val { font-size: 18px; font-weight: 800; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .val small { margin-left: 4px; font-size: inherit; }
  .box :global(input) { width: 5.2em; padding: 3px 8px; border: 1px solid var(--muted); background: var(--card); font-family: var(--font-ui); font-size: 18px; font-weight: 800; text-align: right; }
  .box :global(input:focus) { outline: 3px solid var(--ink); border-color: var(--ink); box-shadow: none; }
  .missing :global(input) { border-color: var(--warn); }
  .note { margin: 0; padding-top: 8px; border-top: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); font-size: 13px; line-height: 1.4; color: var(--muted); }
</style>
