<script lang="ts">
  /** The material in one line; its values and what is wrong with it in small text under the line. */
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
  const name = $derived(table ? table.name : material.isAverage || app.foundCurve ? tr(app.material?.source ?? '') : material.file?.name ?? '');
  /** as in Malzeme's results: the record stops early, so the true UTS can only be larger */
  const least = $derived(r?.open_end && !res?.stats?.sd ? '≥ ' : '');
  const nu = $derived(res?.nu ?? material.inputs.nu);
</script>

<div class="summary" class:dim={app.fitPending}>
  {#if ready && app.material && (table || r)}
    <div class="line">
      <span class="lbl">{t('Malzeme')}:</span> <b class="name">{name}</b>
      <button class="edit" onclick={() => app.setStep('mat')}>{t('değiştir')}</button>
    </div>
    {#if table}
      <p class="small vals">{t('Workbench tablosu')} · E <b>{gpa(app.material.E)}</b> GPa · ν <b>{exact(app.material.nu)}</b></p>
    {:else if r}
      <p class="small vals">E <b>{gpa(r.E)}</b> GPa · R<sub>p0,2</sub> <b>{mpa(r.rp02)}</b> MPa · UTS <b>{least}{mpa(r.uts)}</b> MPa · ν <b>{exact(nu)}</b></p>
      <p class="small">{t('Pekleşme tablosu, numune ölçüleri ve test eğrisi Malzeme adımından geldi.')}</p>
    {/if}
  {:else}
    <div class="line">
      <span class="lbl">{t('Malzeme')}:</span>
      <span class="name">{table && material.tableE === null ? t('E değerini gir.')
        : app.malzemeRefused ? t('Malzeme adımında düzeltilmesi gereken bir değer var.') : t('Önce Malzeme adımında bir test ya da tablo yükle')}</span>
      <button class="edit" onclick={() => app.setStep('mat')}>{t('Malzeme adımına git')}</button>
    </div>
    {#if app.fitError}<p class="small err" role="alert">{@html symInHtml(tr(app.fitError))}</p>{/if}
  {/if}
</div>

<style>
  .summary { display: flex; flex-direction: column; transition: opacity 150ms; }
  .dim { opacity: 0.55; } /* the same as Malzeme's pending results */
  .line { display: flex; align-items: baseline; gap: 5px; font-size: 16px; }
  .lbl { color: var(--muted); }
  .name { flex: 1; min-width: 0; overflow-wrap: anywhere; }
  .edit { flex: none; margin-left: 12px; padding: 2px 0; border-radius: 4px; background: none; text-decoration: underline; text-underline-offset: 3px; }
  .edit:hover:not(:disabled) { background: none; text-decoration-thickness: 2px; }
  .small { margin: 0; font-size: 13px; color: var(--muted); }
  .small b { color: var(--ink); font-weight: 700; }
  .small sub { line-height: 0; }
  .err { color: var(--bad); }
</style>
