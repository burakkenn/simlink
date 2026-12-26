<script lang="ts">
  /** How many of 1000 parts yield, and what makes them do it. */
  import Icon from '../components/Icon.svelte';
  import { short } from '../lib/format';
  import { rich, t, tr } from '../lib/i18n.svelte';
  import { app } from '../lib/store.svelte';
  import { many, whole } from './many.svelte';
  import { part } from './store.svelte';
  import { ONLY_YIELD, partFailed, partJobText } from './words';

  $effect(() => many.open());
  const W = 320, H = 92;
  const top = $derived(Math.max(...many.curves.s, ...many.curves.y, 1));
  const area = (v: Float32Array) => `M0 ${H}` + Array.from(v, (q, i) => `L${((i + 0.5) * W) / v.length} ${(H - (q / top) * (H - 6)).toFixed(1)}`).join('') + `L${W} ${H}Z`;
  const more = $derived(many.share <= 0 ? t('200.000 parça denendi, hepsi dayandı.')
    : many.share < 0.0005 ? t('Çok sayıda üretirsen 100.000 parçadan yaklaşık {n} tanesi kalıcı şekil değiştirir.', { n: Math.max(1, Math.round(many.share * 1e5)) })
    : t('Çok sayıda üretirsen 1000 parçadan ortalama {n} tanesi kalıcı şekil değiştirir.', { n: short(many.share * 1000) }));
  const WHY = ['Malzeme farkı', 'Yük farkı', 'Ölçü farkı'], LESS = ['Dayanmayan parçayı azaltmanın en kısa yolu: daha düzgün malzeme.', 'Dayanmayan parçayı azaltmanın en kısa yolu: gelen yükü daha iyi bilmek.', 'Dayanmayan parçayı azaltmanın en kısa yolu: daha hassas üretim.'];
  const lead = $derived(many.why.indexOf(Math.max(...many.why)));
  const step = $derived(many.end / 100), fine = $derived(many.most >= 0.5 ? 0.05 : many.most >= 0.1 ? 0.01 : 0.001);
  const solving = $derived(part.busy && part.job?.mode === 'many');
  const otherBusy = $derived(app.busy || app.calibBusy);
</script>

{#snippet slide(id: string, name: string, said: string, value: number, end: number, by: number, set: (v: number) => void)}
  <div class="ctl"><label for={id}><span>{name}</span><b>{said}</b></label>
    <input {id} class="slide" type="range" min={id === 'many-load' ? by : 0} max={end} step={by} {value} aria-valuetext={said} style:--p={`${(100 * value) / end}%`} oninput={(e) => set(Number(e.currentTarget.value))} /></div>
{/snippet}

<section class="screen" aria-label={t('1000 parça')}>
  <div class="nav"><button class="word" onclick={() => part.go('result')}>‹ {t('Sonuç')}</button></div>
  <h2 tabindex="-1">{t('1000 parça')}</h2>
  <div class="big" role="status"><b class:bad={many.bent > 0} class:good={!many.bent}>{whole(many.bent)}</b><p>{many.bent ? t('1000 parçanın bu kadarı dayanmaz') : t('1000 parçanın hepsi dayanır')}</p></div>
  <p>{t('Çizimdeki parçada güvenlik {g}.', { g: short(many.factor) })} {many.factor >= 1 && many.bent ? t('Tek parçaya bakınca sorun yok, ama parçalar birbirinin aynısı değil.') : ''} {more}</p>
  {#if !part.row?.say?.settled}<p class="warn"><span aria-hidden="true">⚠</span> {t('Ağ yetersiz: bu sayılar yaklaşık.')}</p>{/if}
  {#if part.row?.say?.by_buckle}<p class="warn"><span aria-hidden="true">⚠</span> {t(ONLY_YIELD)}</p>{/if}
  {#if part.row?.say?.edge_higher}<p class="warn"><span aria-hidden="true">⚠</span> {t('Sabit yüzeyin kenarındaki daha yüksek gerilme burada sayılmıyor.')}</p>{/if}

  {@render slide('many-load', many.unit === '%' ? t('Yük (girdiğinin yüzdesi)') : t('Yük'), many.text(many.load), many.load, many.end, step, (v) => (many.load = v))}
  <button class="word safe" disabled={many.load === many.safe || !many.safe} onclick={() => (many.load = many.safe)}>{t('Yükü {v} yap: ortalama 1000 parçadan en çok 1’i dayanmaz', { v: many.text(many.safe) })}</button>

  <h3>{t('Parçalar birbirinden ne kadar farklı?')}</h3>
  {@render slide('many-y', t('Malzemenin dayanımı'), `±${t('%{v}', { v: short(many.dy) })}`, many.dy, many.dyEnd, 1, (v) => (many.dy = v))}
  {#if many.tested}<p class="small">{many.dy === many.tested.dy ? t('{n} çekme testinin farkından hesaplandı.', { n: many.tested.n }) : t('{n} çekme testine göre ±%{v}.', { n: many.tested.n, v: short(many.tested.dy) })}</p>{/if}
  {@render slide('many-f', t('Gelen yük'), `±${t('%{v}', { v: short(many.df) })}`, many.df, 50, 1, (v) => (many.df = v))}
  {#if many.sizes.length}
    {@render slide('many-t', t('Parçanın ölçüleri'), `±${short(many.dt)} mm`, many.dt, many.most, fine, (v) => (many.dt = v))}
    <p class="small">{t('Şu ölçülerin etkisini ANSYS hesapladı: {list}. En çok etkileyen: {name}.', { list: many.names.join(', '), name: many.names[many.lead] })}{many.sizes.some((q) => !q.settled) ? ` ${t('Birinde ağ yetersiz kaldı, etkisi yaklaşık.')}` : ''}</p>
  {:else if solving}
    <button class="stop" disabled={part.job?.stopping} onclick={() => part.stop()}><Icon name="stop" size={16} /> {t('Durdur')}</button>
    <p class="small" role="status">{partJobText(part.job)}</p>
  {:else}
    <button class="primary wide" disabled={part.busy || otherBusy} onclick={() => part.solveSizes()}>{t('Ölçü farkını da kat')}</button>
    <p class="small">{@html rich(t('ANSYS en zorlanan yere yakın ölçüleri biraz küçük ve biraz büyük çözer; yaklaşık 5 dakika sürer, ayrıntılı bir parçada daha uzun. **İTÜ VPN açık olmalı.**'))}</p>
    {#if part.job?.mode === 'many' && part.job.state === 'durduruldu'}<p class="small" role="status">{t('Hesap durduruldu.')}</p>
    {:else if part.job?.mode === 'many' && partFailed(part.job)}<p class="err" role="alert">{partFailed(part.job)}</p>{/if}
  {/if}
  <p class="small">{t('± demek: 100 parçadan 95’i bu aralıkta kalır.')}{many.tested ? '' : ` ${t('Bu farkları sen tahmin ediyorsun; sonuç onlara çok bağlı.')}`}</p>

  <h3>{t('Neden dayanmıyorlar?')}</h3>
  <div class="plot">
    <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={t('Gerilme ortalama {s} MPa, dayanım ortalama {y} MPa', { s: whole(many.k * many.load), y: whole(many.sy) })}>
      <path d={area(many.curves.s)} fill="var(--series-2)" fill-opacity="0.55" stroke="var(--series-2)" stroke-width="2" vector-effect="non-scaling-stroke" /><path d={area(many.curves.y)} fill="var(--series-1)" fill-opacity="0.4" stroke="var(--series-1)" stroke-width="2" vector-effect="non-scaling-stroke" /></svg>
    <p class="axis"><span>0</span><span>{whole(many.curves.to)} MPa</span></p>
    <p class="keys"><span><i style:background="var(--series-2)"></i>{t('Parçaya gelen gerilme')}</span> <span><i style:background="var(--series-1)"></i>{t('Malzemenin dayanımı')}</span></p>
  </div>
  <p class="small">{t('İki tepe birbirine girdikçe dayanmayan parça çoğalır.')}</p>
  {#if many.why[lead] > 0}
    <div class="why" role="group" aria-label={t('En çok hangisi etkiliyor')}>
      {#each WHY as q, i (q)}{#if i < 2 || many.sizes.length}<div><span>{t(q)}</span><i><i style:transform={`scaleX(${many.why[i]})`} class:on={i === lead}></i></i><b>{t('%{v}', { v: Math.round(100 * many.why[i]) })}</b></div>{/if}{/each}
    </div>
    <p>{many.factor < 1 ? t('Çizimdeki parça bile dayanmıyor: önce yükü azalt ya da parçayı güçlendir.') : t(LESS[lead])}</p>
  {/if}
  {#if many.bent}<button class="word safe" onclick={() => many.show()}>{t('Dayanmayan bir parçayı göster')}</button>{/if}
  <button class="primary wide" onclick={() => many.again()}>{t('Yeni 1000 parça üret')}</button>
  {#if part.error}<p class="err" role="alert">{tr(part.error)}</p>{/if}
</section>

<style>
  p { line-height: 1.45; } h3 { margin: 8px 0 0; font-size: 16px; font-weight: 700; }
  .big { position: sticky; z-index: 1; top: 0; display: flex; align-items: center; gap: 12px; padding: 4px 0; background: var(--bg); }
  .big b { font-size: 60px; font-weight: 800; line-height: 1; letter-spacing: -0.04em; font-variant-numeric: tabular-nums; } .big p { max-width: 11em; font-size: 17px; font-weight: 700; line-height: 1.3; }
  .bad { color: var(--bad); } .good { color: var(--ok); }
  .warn { color: var(--warn); font-size: 14px; font-weight: 700; }
  .screen :is(button, input) { scroll-margin-top: 84px; }
  .ctl label { display: flex; justify-content: space-between; gap: 10px; font-size: 15px; font-weight: 600; } .ctl label b { white-space: nowrap; font-variant-numeric: tabular-nums; } .ctl input { box-sizing: border-box; width: 100%; margin-inline: 0; }
  .safe { min-height: 44px; text-align: left; align-self: flex-start; }
  .stop { display: inline-flex; align-items: center; justify-content: center; gap: 6px; min-height: 50px; border-radius: 12px; font-size: 16px; font-weight: 700; }
  .plot svg { display: block; width: 100%; height: 92px; border-bottom: 1px solid var(--axis); }
  .axis { display: flex; justify-content: space-between; margin: 0; font-size: 13px; color: var(--muted); } .keys { display: flex; flex-wrap: wrap; gap: 2px 14px; margin: 4px 0 0; font-size: 13px; }
  .keys i { display: inline-block; width: 10px; height: 10px; margin-right: 5px; border-radius: 3px; }
  .why { display: grid; gap: 6px; } .why div { display: grid; grid-template-columns: 7.5em 1fr 3em; align-items: center; gap: 10px; font-size: 14px; } .why b { text-align: right; font-variant-numeric: tabular-nums; }
  .why div > i { height: 8px; border-radius: 4px; background: var(--field); overflow: hidden; } .why i i { display: block; height: 100%; background: var(--off); transform-origin: 0 50%; } .why i .on { background: var(--accent); }
</style>
