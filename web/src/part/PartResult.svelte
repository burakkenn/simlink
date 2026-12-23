<script lang="ts">
  /** Does it hold, and how sure is that; the numbers; the load put on with a slider. */
  import ColourScale from '../components/ColourScale.svelte';
  import RowLink from '../components/RowLink.svelte';
  import { reportReady, revealRun } from '../lib/api';
  import { report } from '../lib/report.svelte';
  import { short } from '../lib/format';
  import { t, tr } from '../lib/i18n.svelte';
  import { part } from './store.svelte';
  import { sayPart } from './words';

  const row = $derived(part.row);
  const said = $derived(row ? sayPart(row) : null);
  const say = $derived(row?.say);
  const settled = $derived(!part.moving.stress && !part.moving.shift);
  const warp = $derived(part.scene?.exaggeration ?? 1);
  const percent = $derived(Math.round(part.amount * 100));

  const file = $derived(report.of(part.job?.folder));
  let can = $state({ pdf: true });
  reportReady().then((r) => { can = r; }).catch(() => {});

  async function reveal() {
    part.error = null;
    try { await revealRun(part.job!.folder!); } catch (e) { part.error = (e as Error).message; }
  }
</script>

<section class="screen" aria-label={t('Sonuç')}>
  <div class="nav"><button class="word" onclick={() => part.go('setup')}>‹ {t('Yüzeyler')}</button></div>
  <h2 tabindex="-1">{t('Kendi parçan')}</h2>
  {#if part.view}<p class="small name">{part.view.name}{part.job?.old ? ` · ${t('Eski çalışma açık: {tarih}', { tarih: tr(part.job.old) })}` : ''}</p>{/if}
  {#if row && said && say}
    <p class="verdict" class:bad={said.bad} class:amber={said.amber} role="status">{said.main}</p>
    {#each said.warn as w (w)}<p class="warn"><span aria-hidden="true">⚠</span> {w}</p>{/each}
    <div class="nums">
      <div><b>{say.factor == null ? '–' : short(say.factor)}</b><span>{say.code === 'edge' ? t('Güvenlik katsayısı, kenardan uzakta') : t('Güvenlik katsayısı')}</span></div>
      <div><b>{short(row.outputs.s_watch)} MPa</b><span>{say.edge_higher ? t('Kenardan uzakta') : t('En yüksek gerilme')}{say.settled ? '' : ` (${t('yaklaşık')})`}</span></div>
      <div><b>{short(row.outputs.u_max)} mm</b><span>{t('En çok yer değiştirme')}{part.moving.shift ? ` (${t('yaklaşık')})` : ''}</span></div>
    </div>
    <div>
      <label class="load" for="part-amount"><span>{t('Yükü uygula')}</span><span>{t('%{v}', { v: percent })}</span></label>
      <input id="part-amount" class="slide" type="range" min="0" max="100" value={percent} style:--p={`${percent}%`} oninput={(e) => (part.amount = Number(e.currentTarget.value) / 100)} />
    </div>
    {#if part.scene}
      <ColourScale kind={part.kind} max={part.scene.max[part.kind]} />
      <p class="small">{warp === 1 ? t('Şekil değişimi gerçek ölçüsünde gösteriliyor.') : warp > 1 ? t('Şekil değişimi görünsün diye {k} kat büyütüldü.', { k: short(warp) }) : t('Şekil değişimi ekrana sığsın diye küçültüldü.')}</p>
    {:else if part.sceneState === 'failed' || !row.scene}<p class="err" role="alert">{t('3D sonuç açılamadı.')}</p>
    {:else}<p class="small" role="status">{t('3D sonuç yükleniyor…')}</p>{/if}
    <div>
      <RowLink page="mesh" name={t('Ağ')} state={settled ? t('yakınsadı') : t('yetersiz')} bad={!settled} onclick={() => part.go('mesh')} />
    </div>
    {#if part.job?.folder}
      <button class="primary wide" disabled={report.saving || part.busy} onclick={() => report.save(part.job!.folder!, can, 'part')}>{report.saving ? t('Rapor hazırlanıyor…') : t('Raporu kaydet')}</button>
      {#if file.error}<p class="err" role="alert">{tr(file.error)}</p>{/if}
      {#if file.saved}<p class="small" role="status">{tr(file.saved)}</p>{/if}
    {/if}
    {#if part.job?.folder}<button class="link" onclick={reveal}>{t('Klasörü aç')}</button>{/if}
  {/if}
  {#if part.error}<p class="err" role="alert">{tr(part.error)}</p>{/if}
</section>

<style>
  .name { overflow-wrap: anywhere; }
  .verdict { font-size: 18px; font-weight: 700; line-height: 1.4; }
  .bad { color: var(--bad); }
  .amber, .warn { color: var(--warn); }
  .warn { font-size: 14px; font-weight: 700; line-height: 1.4; }
  .nums { display: grid; grid-template-columns: repeat(3, auto); justify-content: space-between; gap: 10px; }
  .nums span { display: block; max-width: 11em; font-size: 13px; color: var(--muted); }
  .nums b { display: block; font-size: 24px; font-weight: 800; letter-spacing: -0.02em; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .load { display: flex; justify-content: space-between; font-size: 16px; font-weight: 700; }
  .link { align-self: flex-start; }
</style>
