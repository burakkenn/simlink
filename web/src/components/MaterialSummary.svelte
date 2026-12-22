<script lang="ts">
  import Icon from './Icon.svelte';
  import { symInHtml } from '../lib/sym';
  import { app } from '../lib/store.svelte';
  import { material } from '../material/lib/store.svelte';
  import { exact, gpa, mpa } from '../material/lib/format';
  import { t, tr } from '../lib/i18n.svelte';

  const res = $derived(material.result);
  /** the material comes from Malzeme; what is shown is what that step shows */
  const table = $derived(material.table);
  const ready = $derived(!!app.material && (!!table || (!!res && !material.stale)));
  const r = $derived(res?.results ?? null);
  /** the file name, or "Ortalama (n numune)"; a found tail (ters çözüm) is named too, because it changes the material */
  const name = $derived(material.isAverage || app.calibApplied ? tr(app.material?.source ?? '') : material.file?.name ?? '');
  /** as in Malzeme's results: the record stops early, so the true UTS can only be larger */
  const least = $derived(r?.open_end && !res?.stats?.sd ? '≥ ' : '');
  const nu = $derived(res?.nu ?? material.inputs.nu);
</script>

<section class="card pad summary" class:dim={app.fitPending}>
  {#if ready && table && app.material}
    <div class="row">
      <h2>{t('Malzeme')}</h2>
      <span class="chip"><Icon name="file" size={16} /><span class="name">{table.name}</span></span>
      <span class="vals">{t('Workbench tablosu')} · E <b class="mono">{gpa(app.material.E)}</b> GPa · ν <b class="mono">{exact(app.material.nu)}</b></span>
      <button class="edit" onclick={() => app.setStep('mat')}>{t('Malzeme adımında düzenle')}</button>
    </div>
  {:else if ready && r}
    <div class="row">
      <h2>{t('Malzeme')}</h2>
      <span class="chip"><Icon name="file" size={16} /><span class="name">{name}</span></span>
      <span class="vals">E <b class="mono">{gpa(r.E)}</b> GPa · R<sub>p0,2</sub> <b class="mono">{mpa(r.rp02)}</b> MPa · UTS <b class="mono">{least}{mpa(r.uts)}</b> MPa · ν <b class="mono">{exact(nu)}</b></span>
      <button class="edit" onclick={() => app.setStep('mat')}>{t('Malzeme adımında düzenle')}</button>
    </div>
    <p class="note">{t('Pekleşme tablosu, numune ölçüleri ve test eğrisi Malzeme adımından geldi.')}</p>
  {:else}
    <div class="row">
      <h2>{t('Malzeme')}</h2>
      <span class="empty">{table && material.tableE === null ? t('E değerini gir.')
        : app.malzemeRefused ? t('Malzeme adımında düzeltilmesi gereken bir değer var.') : t('Önce Malzeme adımında bir test ya da tablo yükle')}</span>
      <button class="edit" onclick={() => app.setStep('mat')}>{t('Malzeme adımına git')}</button>
    </div>
    {#if app.fitError}<p class="err" role="alert">{@html symInHtml(tr(app.fitError))}</p>{/if}
  {/if}
</section>

<style>
  .pad { padding: 16px 18px; display: flex; flex-direction: column; gap: 8px; transition: opacity 150ms; }
  .dim { opacity: 0.55; } /* the same as Malzeme's pending results */
  .row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 14px; }
  h2 { margin: 0; font-size: 15px; }
  .chip { display: inline-flex; align-items: center; gap: 8px; max-width: 320px; padding: 6px 12px;
    border-radius: 999px; background: var(--tint); color: var(--accent-ink); }
  .name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 600; }
  .vals { color: var(--muted); font-size: 14px; }
  .vals b { color: var(--ink); font-weight: 600; }
  .empty { color: var(--muted); font-size: 13px; }
  .edit { margin-left: auto; }
  .err { margin: 0; font-size: 13px; color: var(--bad); }
  .note { margin: 0; font-size: 12px; color: var(--muted); }
</style>
