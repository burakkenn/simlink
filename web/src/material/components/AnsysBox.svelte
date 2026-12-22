<script lang="ts">
  /** "Workbench tablosu": the material for ANSYS as a file, a table and commands. */
  import { symInHtml } from '../../lib/sym';
  import Icon from './Icon.svelte';
  import { rich, t, tr } from '../../lib/i18n.svelte';
  import { material as app } from '../lib/store.svelte';
  import * as api from '../lib/api';
  import { exact, num } from '../lib/format';
  import { csvName, saveBlob } from '../lib/save';

  const res = $derived(app.result);
  const brittle = $derived(res?.brittle ?? false);
  const off = $derived(!res || app.stale);
  /** With Z the table goes on past the estimated fracture point. */
  const pastFracture = $derived(!!res?.charts.ext?.fracture && res.table.some((r) => r.eps > res.charts.ext.fracture[0]));
  let open = $state(false);
  let why = $state(false);
  let copied = $state(false);
  let err = $state<string | null>(null);
  let copyTimer: ReturnType<typeof setTimeout> | null = null;

  async function downloadCsv() {
    const req = app.request();
    if (!req) return;
    err = null;
    try {
      const blob = await api.exportCsv(req);
      // the system "Save as" window opens with this name; the user can rename it and pick the folder
      const name = app.isAverage
        ? csvName(app.specimens[0].info.name, res?.stats?.n_specimens, app.title)
        : csvName(app.file?.name ?? '', undefined, app.title, app.multi);
      await saveBlob(blob, name);
    } catch (e) {
      err = e instanceof api.ApiError ? e.message : 'CSV kaydedilemedi.';
    }
  }

  async function copyApdl() {
    const req = app.request();
    if (!req) return;
    err = null;
    try {
      await navigator.clipboard.writeText(await api.exportApdl(req));
      copied = true;
      if (copyTimer) clearTimeout(copyTimer);
      copyTimer = setTimeout(() => (copied = false), 2000);
    } catch (e) {
      err = e instanceof api.ApiError ? e.message : 'Panoya kopyalanamadı.';
    }
  }
</script>

<div class="ansys">
  {#if app.stale}<p class="lock">{t('Sonuçlar güncellenince açılır.')}</p>{/if}

  {#if brittle && res}
    <p class="brittle">
      {@html symInHtml(rich(t("Plastisite tablosu yok: Rp0,2 ya da pekleşme eğrisi belirlenemedi. Isotropic Elasticity: E = `{E} MPa`, ν = `{nu}`. ANSYS'te sadece E ve ν gir.",
        { E: num(res.results.E, 0), nu: exact(res.nu ?? app.inputs.nu) })))}
    </p>
  {:else}
    <button class="primary btn" disabled={off} onclick={downloadCsv}><Icon name="download" size={16} /> {t('Workbench CSV indir')}</button>
    <button class="btn" disabled={off} aria-expanded={open} onclick={() => (open = !open)}>
      <Icon name="table" size={16} /> {open ? t('Tabloyu gizle') : t('Tabloyu göster')}
    </button>
  {/if}
  <button class="btn" disabled={off} onclick={copyApdl}>
    <Icon name={copied ? 'check' : 'copy'} size={16} /> {copied ? t('Kopyalandı') : t('APDL komutlarını kopyala')}
  </button>

  {#if err}<p class="err" role="alert">{tr(err)}</p>{/if}

  {#if open && res && !brittle && !app.stale}
    <div class="tbl">
      <table>
        <thead><tr><th>{t('Plastik gerinim')}</th><th>{t('Gerçek gerilme (MPa)')}</th><th>{t('Kaynak')}</th></tr></thead>
        <tbody>
          {#each res.table as row}
            <tr><td class="mono">{num(row.eps, 5)}</td><td class="mono">{num(row.sigma, 1)}</td><td>{tr(row.source)}</td></tr>
          {/each}
        </tbody>
      </table>
    </div>
  {/if}

  {#if pastFracture}<p class="note">{t("Tablo, Z'den tahmin edilen kopma noktasını aşıyor; kopma ölçütü içermez.")}</p>{/if}
  <p class="unit"><span class="mono">{t('Birimler: MPa · mm-t-N-s')}</span></p>
  <p class="warn">
    <Icon name="warn" size={16} />
    <span>{@html rich(t("Workbench'te gerilme birimini **MPa** yap."))}
      <button class="why" aria-expanded={why} onclick={() => (why = !why)}>{why ? t('Gizle') : t('Neden?')}</button></span>
  </p>
  {#if why}<p class="more">{@html rich(t("Birim kontrolü: yapıştırmadan önce Engineering Data'da gerilme sütununun birimini **MPa** yap (veya Units menüsünden Metric (tonne, mm, s, …) sistemini seç). Workbench gerilmeyi Pa olarak alıyorsa değerler 10⁶ kat küçük girilir."))}</p>{/if}
</div>

<style>
  .ansys { display: flex; flex-direction: column; gap: 10px; }
  .btn { display: flex; align-items: center; justify-content: center; gap: 8px; width: 100%; min-height: 46px; border-radius: 12px; font-size: 16px; font-weight: 700; }
  .btn:not(.primary) { border: 1.5px solid var(--ink); background: none; }
  .lock { margin: 0; font-size: 14px; color: var(--warn); }
  .note { margin: 0; font-size: 14px; color: var(--muted); }
  .brittle { margin: 0; font-size: 15px; }
  .err { margin: 0; color: var(--bad); font-size: 14px; }
  .tbl { max-height: 300px; overflow: auto; }
  table { width: 100%; border-collapse: collapse; font-size: 14px; }
  th { position: sticky; top: 0; background: var(--bg); text-align: left; padding: 6px 8px 6px 0; color: var(--muted); font-weight: 600; }
  td { padding: 5px 8px 5px 0; border-top: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); }
  .unit { margin: 0; font-size: 14px; color: var(--muted); }
  .warn { display: flex; gap: 8px; margin: 0; font-size: 14px; }
  .why { padding: 0; border-radius: 4px; background: none; font-weight: 700; font-size: inherit; text-decoration: underline; text-underline-offset: 3px; }
  .why:hover:not(:disabled) { background: none; }
  .more { margin: 0 0 0 24px; font-size: 14px; line-height: 1.45; color: var(--muted); }
  .warn :global(svg) { flex: none; color: var(--warn); margin-top: 1px; }
</style>
