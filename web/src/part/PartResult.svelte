<script lang="ts">
  /** Does it hold, and how sure is that; the numbers; the load put on with a slider. */
  import ColourScale from '../components/ColourScale.svelte';
  import Icon from '../components/Icon.svelte';
  import RowLink from '../components/RowLink.svelte';
  import { reportReady, revealRun } from '../lib/api';
  import { report } from '../lib/report.svelte';
  import { short } from '../lib/format';
  import { rich, t, tr } from '../lib/i18n.svelte';
  import { app } from '../lib/store.svelte';
  import { factorText, groupText, rowOf, sayBodies } from './bodies';
  import { part } from './store.svelte';
  import { carries, partFailed, partJobText, sayBeyond, sayPart } from './words';

  const row = $derived(part.row);
  const each = $derived(!!row?.say?.bodies && part.many);
  const said = $derived(!row ? null : each ? sayBodies(row.say!, part.view!.bodies!, !part.loose.length) : sayPart(row));
  const say = $derived(row?.say);
  const settled = $derived(!part.moving.stress && !part.moving.shift);
  const warp = $derived(part.scene?.exaggeration ?? 1);
  const percent = $derived(Math.round(part.amount * 100));

  const past = $derived(part.past);
  const beyond = $derived(past ? sayBeyond(past) : null);
  const end = $derived(past?.u_left == null ? past?.top ?? 100 : 200);
  const otherBusy = $derived(app.busy || app.calibBusy);
  const solving = $derived(part.busy && part.job?.mode === 'beyond');
  const living = $derived(part.busy && part.job?.mode === 'live');
  const curing = $derived(part.busy && part.job?.mode === 'doctor');

  const file = $derived(report.of(part.job?.folder));
  let can = $state({ pdf: true });
  reportReady().then((r) => { can = r; }).catch(() => {});

  async function reveal() {
    part.error = null;
    try { await revealRun(part.job!.folder!); } catch (e) { part.error = (e as Error).message; }
  }
</script>

{#snippet colours()}
  {#if part.scene}
    <ColourScale kind={part.kind} max={(part.shown ?? part.scene).max[part.kind]} />
    <p class="small">{warp === 1 ? t('Şekil değişimi gerçek ölçüsünde gösteriliyor.') : warp > 1 ? t('Şekil değişimi görünsün diye {k} kat büyütüldü.', { k: short(warp) }) : t('Şekil değişimi ekrana sığsın diye küçültüldü.')}</p>
  {:else if part.sceneState === 'failed' || !(past || row?.scene)}<p class="err" role="alert">{t('3D sonuç açılamadı.')}</p>
  {:else}<p class="small" role="status">{t('3D sonuç yükleniyor…')}</p>{/if}
{/snippet}

<section class="screen" aria-label={t('Sonuç')}>
  <div class="nav"><button class="word" onclick={() => part.go(part.swept ? 'sweep' : 'setup')}>‹ {part.swept ? t('Bütün ölçüler') : t('Yüzeyler')}</button></div>
  <h2 tabindex="-1">{t('Kendi parçan')}</h2>
  {#if part.view}<p class="small name">{part.view.name}{part.swept ? ` · ${part.range.name} → ${part.range.text(part.range.steps[part.case])}` : ''}{part.job?.old ? ` · ${t('Eski çalışma açık: {tarih}', { tarih: tr(part.job.old) })}` : ''}</p>{/if}
  {#if row && said && say}
    {#if past && beyond}
    <p class="verdict" class:bad={beyond.bad} class:amber={beyond.amber} role="status">{beyond.main}</p>
    {#each beyond.warn as w (w)}<p class="warn"><span aria-hidden="true">⚠</span> {w}</p>{/each}
    <div class="nums">
      <div><b>{carries(past)}</b><span>{beyond.limit}</span></div>
      <div><b>{past.u_left == null ? '–' : `${short(past.u_left)} mm`}</b><span>{t('Yük kalkınca kalan eğilme')}</span></div>
      <div><b>{t('%{v}', { v: short(past.yielded_pct) })}</b><span>{t('Parçanın kalıcı şekil değiştiren kısmı')}</span></div>
    </div>
    <div>
      <label class="load" for="part-amount"><span>{past.u_left == null ? t('Yükü uygula') : t('Yükle, sonra bırak')}</span><span>{part.amount >= 199.5 ? t('yük kalktı') : part.amount > 100 ? t('%{v} yük, bırakılıyor', { v: Math.round(200 - part.amount) }) : t('%{v} yük', { v: Math.round(part.amount) })}</span></label>
      <input id="part-amount" class="slide" type="range" min="0" max={end} value={part.amount} style:--p={`${(100 * part.amount) / end}%`} oninput={(e) => (part.amount = Number(e.currentTarget.value))} />
      <div class="ends"><span>{t('Yük yok')}</span>{#if past.u_left == null}<span>{t('Taşıyabildiği son yük')}</span>{:else}<span>{t('Tam yük')}</span><span>{t('Yük kalktı')}</span>{/if}</div>
    </div>
    {@render colours()}
    <p class="small">{beyond.note}</p>
    <button class="link" onclick={() => part.showBeyond(false)}>‹ {t('Akmaya kadar olan sonuç')}</button>
    {:else}
    <p class="verdict" class:bad={said.bad} class:amber={said.amber} role="status">{said.main}</p>
    {#each said.warn as w (w)}<p class="warn"><span aria-hidden="true">⚠</span> {w}</p>{/each}
    {#if each}
    <div role="group" aria-label={t('Parçalar')}>
      <div class="tr head" aria-hidden="true"><span>{t('Parça')}</span><span>{t('Gerilme')}</span><span>{t('Güvenlik')}</span></div>
      {#each part.groups as g, i (i)}
        {@const r = rowOf(g, say)}
        <button class="tr" class:sel={part.group === i} aria-pressed={part.group === i} onclick={() => part.light(i)}><b>{groupText(g)}</b><span>{r.settled ? '' : '≈ '}{short(r.s)} MPa</span><span>{factorText(r.factor)}</span></button>
      {/each}
      <p class="small after">{part.group === null ? t('Bir parçaya bas, yalnız o görünsün.') : t('Aynı satıra yeniden bas, hepsi geri gelsin.')} {t('En çok yer değiştirme')} {short(row.outputs.u_max)} mm{part.moving.shift ? ` (${t('yaklaşık')})` : ''}.</p>
    </div>
    {:else}
    <div class="nums">
      <div><b>{say.factor == null ? '–' : short(say.factor)}</b><span>{say.code === 'edge' ? t('Güvenlik katsayısı, kenardan uzakta') : t('Güvenlik katsayısı')}</span></div>
      <div><b>{short(row.outputs.s_watch)} MPa</b><span>{say.edge_higher ? t('Kenardan uzakta') : t('En yüksek gerilme')}{say.settled ? '' : ` (${t('yaklaşık')})`}</span></div>
      <div><b>{short(row.outputs.u_max)} mm</b><span>{t('En çok yer değiştirme')}{part.moving.shift ? ` (${t('yaklaşık')})` : ''}</span></div>
    </div>
    {/if}
    <div>
      <label class="load" for="part-amount"><span>{t('Yükü uygula')}</span><span>{t('%{v}', { v: percent })}</span></label>
      <input id="part-amount" class="slide" type="range" min="0" max="100" value={percent} style:--p={`${percent}%`} oninput={(e) => (part.amount = Number(e.currentTarget.value) / 100)} />
    </div>
    {@render colours()}
    {#if say.code === 'over' && part.job?.beyond}
      <button class="primary wide" onclick={() => part.showBeyond(true)}>{t('Akmadan sonrasını göster')}</button>
    {:else if say.code === 'over' && each}<p class="small">{t('Akmadan sonrası yalnız tek parçalı dosyalarda hesaplanıyor.')}</p>
    {:else if say.code === 'over' && part.swept}
      <p class="small">{t('Akmadan sonrası için bu ölçüyü kullanıp parçayı tek başına çöz.')}</p>
      <button class="word use" onclick={() => part.useCase()}>{t('Bu ölçüyü kullan')}</button>
    {:else if say.code === 'over'}
      {#if solving}
        <button class="stop" disabled={part.job?.stopping} onclick={() => part.stop()}><Icon name="stop" size={16} /> {t('Durdur')}</button>
        <p class="small" role="status">{partJobText(part.job)}</p>
      {:else}
        <button class="primary wide" disabled={part.busy || otherBusy} onclick={() => part.solveBeyond()}>{t('Akmadan sonrasını hesapla')}</button>
        <p class="small">{#if otherBusy}{t('Hazır numunelerde bir çözüm sürüyor; bitince çözebilirsin.')}{:else}{@html rich(t('Birkaç dakika sürer, ayrıntılı bir parçada 10 dakikayı bulabilir. ANSYS lisansı için **İTÜ VPN açık olmalı.**'))}{/if}</p>
        {#if part.job?.mode === 'beyond' && part.job.state === 'durduruldu'}<p class="small" role="status">{t('Hesap durduruldu.')}</p>
        {:else if part.job?.mode === 'beyond' && partFailed(part.job)}<p class="err" role="alert">{partFailed(part.job)}</p>{/if}
      {/if}
    {/if}
    {#if part.liveFits}
      {#if living}
        <button class="stop" disabled={part.job?.stopping} onclick={() => part.stop()}><Icon name="stop" size={16} /> {t('Durdur')}</button>
        <p class="small" role="status">{partJobText(part.job)}</p>
      {:else}
        <div class="pair">
          <button class="primary wide" disabled={!part.liveKey && (part.busy || otherBusy)} onclick={() => part.tryLive()}>{t('Canlı dene')}</button>
          {#if say.yield}<button class="primary wide" disabled={!part.crackKey && (part.busy || otherBusy)} onclick={() => part.tryLive('crack')}>{t('Kırık dedektifi')}</button>{/if}
        </div>
        <p class="small">{t('Yükün yönünü ve malzemeyi değiştir, sonucu hemen gör.')} {say.yield ? t('Parçan kırıldıysa yerini göster, hangi yükün kırdığını bulsun.') : t('Kırık dedektifi için malzemenin akma gerilmesi gerekir.')}
          {#if !part.liveKey}{@html rich(t('ANSYS önce parçayı bir kez üç yönde çözer, bir iki dakika sürer; **İTÜ VPN açık olmalı.**'))}{/if}</p>
        {#if part.job?.mode === 'live' && part.job.state === 'durduruldu'}<p class="small" role="status">{t('Hesap durduruldu.')}</p>
        {:else if part.job?.mode === 'live' && partFailed(part.job)}<p class="err" role="alert">{partFailed(part.job)}</p>{/if}
      {/if}
    {:else if !each && !part.swept}<p class="small">{t('Canlı dene tek parçalı dosyada, tek kuvvetle ve kendi ağırlığı kapalıyken çalışır.')}</p>{/if}
    {#if part.doctorFits}
      {#if curing}
        <button class="stop" disabled={part.job?.stopping} onclick={() => part.stop()}><Icon name="stop" size={16} /> {t('Durdur')}</button>
        <p class="small" role="status">{partJobText(part.job)} {t('Durdurursan o ana kadar çözülenler kalır.')}</p>
      {:else}
        <div class="pair">
          <button class="primary wide" disabled={!part.doctorKey && (part.busy || otherBusy)} onclick={() => part.askDoctor()}>{t('Parça doktoru')}</button>
          {#if part.manyFits}<button class="primary wide" onclick={() => part.go('many')}>{t('1000 parça')}</button>{/if}
        </div>
        <p class="small">{#if part.doctorKey}{t('Küçük değişiklikler denendi: hangisi parçayı güçlendirir, nereden hafifletebilirsin gör.')}{:else}{@html rich(t('Doktor küçük değişiklikleri tek tek dener, hangisi güçlendirir ya da hafifletir söyler. ANSYS’te 10 dakikayı bulur, ayrıntılı parçada daha uzun sürer; **İTÜ VPN açık olmalı.**'))}{/if} {part.manyFits ? t('1000 parça üretsen kaçı eğilir, onu da gör.') : ''}</p>
        {#if part.job?.mode === 'doctor' && part.job.state === 'durduruldu'}<p class="small" role="status">{t('Hesap durduruldu.')}</p>
        {:else if part.job?.mode === 'doctor' && partFailed(part.job)}<p class="err" role="alert">{partFailed(part.job)}</p>{/if}
      {/if}
    {:else if !each && !part.swept}<p class="small">{t('Parça doktoru için malzemenin akma gerilmesi gerekir.')}</p>{/if}
    <div>
      <RowLink page="mesh" name={t('Ağ')} state={settled ? t('yakınsadı') : t('yetersiz')} bad={!settled} onclick={() => part.go('mesh')} />
    </div>
    {#if part.job?.folder && !part.swept}
      <button class="primary wide" disabled={report.saving || part.busy} onclick={() => report.save(part.job!.folder!, can, 'part')}>{report.saving ? t('Rapor hazırlanıyor…') : t('Raporu kaydet')}</button>
      {#if file.error}<p class="err" role="alert">{tr(file.error)}</p>{/if}
      {#if file.saved}<p class="small" role="status">{tr(file.saved)}</p>{/if}
    {/if}
    {#if part.job?.folder && !part.swept}<button class="link" onclick={reveal}>{t('Klasörü aç')}</button>{/if}
    {/if}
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
  .ends { display: flex; justify-content: space-between; margin-top: 4px; font-size: 13px; color: var(--muted); }
  .tr { display: grid; grid-template-columns: 1fr 96px 122px; align-items: center; gap: 8px; width: 100%; min-height: 44px; padding: 4px 8px; border-radius: 8px;
    border-bottom: 1px solid color-mix(in srgb, var(--ink) 16%, transparent); background: none; text-align: right; font-size: 15px; font-variant-numeric: tabular-nums; }
  .tr > :first-child { min-width: 0; text-align: left; overflow-wrap: anywhere; }
  .head { min-height: 24px; font-size: 13px; color: var(--muted); }
  .sel, .sel:hover:not(:disabled) { background: var(--ink); color: var(--bg); }
  .after { margin-top: 6px; }
  .stop { display: inline-flex; align-items: center; justify-content: center; gap: 6px; min-height: 50px; border-radius: 12px; font-size: 16px; font-weight: 700; }
  .pair { display: grid; grid-auto-flow: column; grid-auto-columns: 1fr; gap: 8px; }
  .pair button { padding-inline: 6px; }
  .link, .use { align-self: flex-start; }
</style>
