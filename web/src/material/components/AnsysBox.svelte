<script lang="ts">
  import { symInHtml } from '../../lib/sym';
  import Icon from './Icon.svelte';
  import { rich, t, tr } from '../../lib/i18n.svelte';
  import { tip } from '../../lib/tip';
  import { app as sim } from '../../lib/store.svelte';
  import { material as app } from '../lib/store.svelte';
  import * as api from '../lib/api';
  import { exact, num } from '../lib/format';
  import { csvName, saveBlob } from '../lib/save';

  const res = $derived(app.result);
  const brittle = $derived(res?.brittle ?? false);
  const off = $derived(app.table ? app.tableE === null : !res || app.stale);
  const why_off = $derived(app.table ? t('E değerini gir.') : t('Önce bir test yükle ve sonucu gör.'));
  /** With Z the table goes on past the estimated fracture point. */
  const pastFracture = $derived(!!res?.charts.ext?.fracture && res.table.some((r) => r.eps > res.charts.ext.fracture[0]));
  let open = $state(false);
  let why = $state(false);
  let copied = $state(false);
  let err = $state<string | null>(null);
  let going = $state(false);
  /** "Simülasyona geç →": the simulation takes what this step shows, then its analysis opens */
  async function goSimulate() {
    going = true;
    const ok = await sim.useFitMaterial();
    going = false;
    if (!ok) return; // the reason is shown on this step
    // the last used of Çekme / Çentikli stays; after Delikli plaka, Çekme
    if (sim.templateKey === 'plate') sim.selectTemplate(sim.tensileKey);
    sim.setStep('sim');
  }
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
  <h2>{t("ANSYS'e aktar")}</h2>
  <button class="primary btn" disabled={off || going} onclick={goSimulate}
    use:tip={off ? why_off : undefined}>{t('Simülasyona geç →')}</button>
  {#if app.table && off}<p class="lock">{why_off}</p>{/if}
  {#if sim.buttonError}<p class="err" role="alert">{@html symInHtml(tr(sim.buttonError))}</p>{/if}
  {#if app.table}
    <!-- the table is already the Workbench CSV: nothing more to export -->
  {:else if !app.file}
    <p class="empty">{t('Sonuçlar hesaplanınca Workbench CSV ve APDL komutları burada hazır olur.')}</p>
  {:else}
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
  <p class="unit"><span class="chip mono">{t('Birimler: MPa · mm-t-N-s')}</span></p>
  <p class="warn">
    <Icon name="warn" size={16} />
    <span>{@html rich(t("Workbench'te gerilme birimini **MPa** yap."))}
      <button class="why" aria-expanded={why} onclick={() => (why = !why)}>{why ? t('Gizle') : t('Neden?')}</button></span>
  </p>
  {#if why}<p class="more">{@html rich(t("Birim kontrolü: yapıştırmadan önce Engineering Data'da gerilme sütununun birimini **MPa** yap (veya Units menüsünden Metric (tonne, mm, s, …) sistemini seç). Workbench gerilmeyi Pa olarak alıyorsa değerler 10⁶ kat küçük girilir."))}</p>{/if}
  {/if}
</div>

<style>
  .ansys { padding: 16px 18px; display: flex; flex-direction: column; gap: 8px; }
  h2 { margin: 0 0 4px; font-size: 14px; color: var(--muted); font-weight: 600; }
  .btn { display: flex; align-items: center; justify-content: center; gap: 8px; width: 100%; }
  .empty { margin: 4px 0 0; font-size: 13px; line-height: 1.5; color: var(--muted); }
  .lock { margin: 0; font-size: 12px; color: var(--warn); }
  .note { margin: 0; font-size: 12px; color: var(--muted); }
  .brittle { margin: 0; font-size: 13px; }
  .err { margin: 0; color: var(--warn); font-size: 13px; }
  .tbl { max-height: 240px; overflow: auto; border-radius: 9px; background: var(--field); }
  table { width: 100%; border-collapse: collapse; font-size: 12px; }
  th { position: sticky; top: 0; background: var(--field); text-align: left; padding: 6px 8px; color: var(--muted); font-weight: 600; }
  td { padding: 4px 8px; }
  .unit { margin: 4px 0 0; }
  .chip { display: inline-block; padding: 3px 10px; font-size: 12px; border-radius: 999px; background: var(--tint); color: var(--accent-ink); }
  .warn { display: flex; gap: 8px; margin: 0; font-size: 12px; color: var(--muted); }
  .why { padding: 0; background: none; color: var(--accent-ink); font-weight: 600; font-size: inherit; }
  .more { margin: 0 0 0 24px; font-size: 12px; line-height: 1.45; color: var(--muted); }
  .warn :global(svg) { flex: none; color: var(--warn); margin-top: 1px; }
</style>
