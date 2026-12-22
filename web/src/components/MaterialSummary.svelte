<script lang="ts">
  import Icon from './Icon.svelte';
  import { app } from '../lib/store.svelte';
  import { material } from '../material/lib/store.svelte';
  import { exact, gpa, mpa } from '../material/lib/format';
  import { t, tr } from '../lib/i18n.svelte';

  const res = $derived(material.result);
  /** the material of this tab comes from Malzeme; what is shown is what that step shows */
  const ready = $derived(app.fromFit && !!app.material && !!res && !material.stale);
  const r = $derived(res?.results ?? null);
  /** the file name, or "Ortalama (n numune)"; a found tail (ters çözüm) is named too, because it changes the material */
  const name = $derived(material.isAverage || app.calibApplied ? tr(app.material?.source ?? '') : material.file?.name ?? '');
  /** as in Malzeme's results: the record stops early, so the true UTS can only be larger */
  const least = $derived(r?.open_end && !res?.stats?.sd ? '≥ ' : '');
  const nu = $derived(res?.nu ?? material.inputs.nu);
</script>

<section class="card pad summary" class:dim={app.fitPending}>
  {#if ready && r}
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
      <span class="empty">{t('Önce Malzeme adımında bir test ya da tablo yükle')}</span>
      <button class="edit" onclick={() => app.setStep('mat')}>{t('Malzeme adımına git')}</button>
    </div>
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
  .note { margin: 0; font-size: 12px; color: var(--muted); }
</style>
