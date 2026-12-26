<script lang="ts">
  /** The load turned by hand; every number follows at once. */
  import ColourScale from '../components/ColourScale.svelte';
  import NumberBox from '../components/NumberBox.svelte';
  import { short } from '../lib/format';
  import { t } from '../lib/i18n.svelte';
  import { app } from '../lib/store.svelte';
  import { live } from './live.svelte';
  import type { Way } from './live';
  import { groupOf, GROUPS, materialName } from './material';
  import { part } from './store.svelte';
  import { massText, sayLive } from './words';

  $effect(() => { void live.open(); return () => live.rest(); });
  const say = $derived(live.state === 'ready' && part.row?.say ? sayLive({ stress: live.stress, edge: live.edge, sy: live.material.sy, carries: live.carries,
    settled: part.row.say.settled, large: live.shift() > 0.5 * (part.job?.part?.thickness ?? Infinity), changed: live.changed, slender: !!part.row.say.by_buckle }) : null);
  /** for a screen reader: once, when the hand has come to rest */
  let spoken = $state('');
  $effect(() => {
    const now = say ? [say.main, `${short(live.stress)} MPa`, ...say.warn].join(' ') : '', id = setTimeout(() => (spoken = now), 700);
    return () => clearTimeout(id);
  });
  const like = (d: Way) => d[0] * live.dir[0] + d[1] * live.dir[1] + d[2] * live.dir[2];
  /** with a pin in a hole the opposite direction is another load */
  const at = (d: Way) => (live.oneWay ? like(d) : Math.abs(like(d))) > 0.9995;
  const WAYS: [string, Way][] = [['Aşağı', [0, 0, -1]], ['Yukarı', [0, 0, 1]], ['+X', [1, 0, 0]], ['−X', [-1, 0, 0]], ['+Y', [0, 1, 0]], ['−Y', [0, -1, 0]]];
  /** three digits, never above what it is */
  const floor3 = (v: number) => { const p = 10 ** (Math.floor(Math.log10(v)) - 2); return Number((Math.floor(v / p + 1e-9) * p).toPrecision(3)); };
  const least = $derived(live.most / 100);
  /** the group whose materials are in the table: that of the part's own one until another is tapped */
  let group = $state('');
  const kind = $derived(group || groupOf(part.mat.from));
  const force = (v: number | null) => { if (v && v > 0) live.push(v); };
</script>

<section class="screen" aria-label={t('Canlı dene')}>
  <div class="nav"><button class="word" onclick={() => part.go('result')}>‹ {t('Sonuç')}</button></div>
  <h2 tabindex="-1">{t('Canlı dene')}</h2>
  {#if say}
    <p class="verdict" class:bad={say.bad} class:amber={say.amber}>{say.main} {#if live.carries}<span>{live.edge > live.stress ? t('Kenardan uzakta akma {n} N ile başlar.', { n: short(floor3(live.carries)) }) : t('Bu yönde akmadan en çok {n} N taşır.', { n: short(floor3(live.carries)) })}</span>{/if}</p>
    <p class="spoken" role="status">{spoken}</p>
    <div class="nums">
      <div><b class:bad={say.bad}>{live.material.sy ? short(live.material.sy / live.stress) : '–'}</b><span>{t('Güvenlik katsayısı')}</span></div>
      <div><b>{short(live.stress)} MPa</b><span>{live.edge > live.stress ? t('Kenardan uzakta') : t('En yüksek gerilme')}</span></div>
      <div><b>{short(live.shift())} mm</b><span>{t('En çok yer değiştirme')}</span></div>
    </div>
    <div class="notes">
      {#each say.warn as w (w)}<p class="warn"><span aria-hidden="true">⚠</span> {w}</p>
      {:else}<p class="small">{t('ANSYS’in çözdüğü yön ve malzeme.')}</p>{/each}
    </div>
    <div class="group">
      <h3>{t('Yükün yönü')}</h3>
      <p class="small">{t('Parçanın üstündeki turuncu topu sürükle.')}</p>
      <div class="two">
        <button class="pill" class:on={at(live.worst)} aria-pressed={at(live.worst)} onclick={() => live.turn(live.worst, !live.oneWay)}>{t('En kötü yön')}<small>{short(live.stressAt(live.worst))} MPa</small></button>
        <button class="pill" class:on={at(live.best)} aria-pressed={at(live.best)} onclick={() => live.turn(live.best, !live.oneWay)}>{t('En dayanıklı yön')}<small>{short(live.stressAt(live.best))} MPa</small></button>
      </div>
      <div class="ways" role="group" aria-label={t('Yön')}>
        {#each WAYS as [name, d] (name)}<button class="word" class:on={like(d) > 0.9995} aria-pressed={like(d) > 0.9995} onclick={() => live.turn(d)}>{t(name)}</button>{/each}
        <button class="word" class:on={like(live.solved) > 0.9995} aria-pressed={like(live.solved) > 0.9995} onclick={() => live.turn(live.solved)}>{t('Çözülen yön')}</button>
      </div>
      <label class="check"><input type="checkbox" bind:checked={live.map} /> <span>{t('Bütün yönleri renklendir')}</span></label>
      {#if live.map}<p class="small">{live.material.sy ? t('Her nokta bir yön: mavi rahat, kırmızı akıyor.') : t('Her nokta bir yön: mavi rahat, kırmızı en kötüsü.')}</p>{/if}
    </div>
    <div class="group">
      <div class="load"><label for="live-force">{t('Yük')}</label><span class="num"><NumberBox label={`${t('Yük')} (N)`} value={Number(live.force.toPrecision(6))} onchange={force} /> N</span></div>
      <input id="live-force" class="slide" type="range" min={least} max={live.most} step={least} value={live.force} style:--p={`${(100 * (Math.min(live.force, live.most) - least)) / (live.most - least)}%`} oninput={(e) => force(Number(e.currentTarget.value))} />
    </div>
    <div class="group" role="group" aria-label={t('Malzeme')}>
      <h3>{t('Malzeme')}</h3>
      <div class="ways" role="group" aria-label={t('Hazır malzemeler')}>
        {#each GROUPS as [name] (name)}<button class="word" class:on={kind === name} aria-pressed={kind === name} onclick={() => (group = name)}>{t(name)}</button>{/each}
      </div>
      <div class="tr head" aria-hidden="true"><span></span><span>{t('Güvenlik')}</span><span>{t('Yer değ.')}</span><span>{t('Kütle')}</span></div>
      {#each live.list as m, i (i)}{#if !i || i === live.mat || groupOf(m.name) === kind}
        <button class="tr" class:on={i === live.mat} aria-pressed={i === live.mat} onclick={() => live.choose(i)}>
          <b>{i ? t(m.name) : materialName(part.mat, app.material)}</b><span class:low={!!m.sy && m.sy < live.stress}>{m.sy ? short(m.sy / live.stress) : '–'}</span><span>{short(live.shift(m))} mm</span><span>{m.rho ? massText((part.view!.volume * m.rho) / 1000) : '–'}</span></button>
      {/if}{/each}
    </div>
    <ColourScale kind={part.kind} max={part.kind === 'vonmises' ? live.top : live.shift()} />
    <p class="small">{part.kind !== 'vonmises' ? t('Şekil değişimi görünsün diye büyütüldü.') : live.material.sy ? t('Ölçeğin sonu malzemenin akma sınırı: kırmızıya yaklaşan yer akmaya yakındır.') : t('Ölçeğin sonu bu yöndeki en yüksek gerilme.')}</p>
    <button class="primary wide" disabled={part.busy || app.busy || app.calibBusy} onclick={() => live.solve()}>{t('Bu hâliyle ANSYS’te çöz')}</button>
    <p class="small">{t('Bu yönü, yükü ve malzemeyi alıp parçayı yeniden çözer; ağ da yeni yüke göre sıklaşır.')}</p>
  {:else if live.state === 'failed'}<p class="err" role="alert">{t('Canlı veriler açılamadı.')}</p>
    <button class="primary wide" onclick={() => void live.open()}>{t('Yeniden dene')}</button>
  {:else}<p class="small" role="status">{t('Hazırlanıyor…')}</p>{/if}
</section>

<style>
  .verdict { font-size: 18px; font-weight: 700; line-height: 1.4; }
  .verdict span { display: block; font-size: 14px; font-weight: 600; color: var(--muted); }
  .bad { color: var(--bad); }
  .amber, .warn { color: var(--warn); }
  .warn { font-size: 14px; font-weight: 700; line-height: 1.4; }
  .spoken { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  /* the answer stays in sight while the list below is used */
  .nums { position: sticky; z-index: 1; top: 0; padding: 6px 0; background: var(--bg); display: grid; grid-template-columns: 0.8fr 1.1fr 1fr; gap: 10px; }
  .nums::after { content: ''; position: absolute; inset: 100% 0 auto; height: 12px; background: linear-gradient(var(--bg), transparent); pointer-events: none; }
  .nums span { display: block; font-size: 13px; color: var(--muted); }
  .nums b { display: block; font-size: 24px; font-weight: 800; letter-spacing: -0.02em; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .screen :global(:is(button, input)) { scroll-margin-top: 84px; }
  /* room for one of them: what is below stands still while the load is turned */
  .notes { display: grid; align-content: start; gap: 6px; min-height: 40px; }
  h3 { margin: 0; font-size: 16px; font-weight: 700; }
  .group { display: grid; gap: 6px; padding-top: 6px; }
  .two { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .pill { min-height: 46px; padding: 6px 8px; border-radius: 12px; background: var(--field); font-size: 15px; font-weight: 700; }
  .pill small { display: block; font-size: 13px; font-weight: 600; font-variant-numeric: tabular-nums; opacity: 0.85; }
  .pill.on, .pill.on:hover:not(:disabled) { background: var(--ink); color: var(--bg); }
  .ways { display: flex; flex-wrap: wrap; gap: 0 18px; }
  .ways button { font-size: 15px; }
  .check { display: flex; align-items: center; gap: 10px; min-height: 44px; font-size: 15px; font-weight: 600; cursor: pointer; }
  .check input { width: 20px; height: 20px; min-height: 0; accent-color: var(--accent); }
  .slide { height: 44px; }
  .load { display: flex; align-items: center; justify-content: space-between; font-size: 16px; font-weight: 700; }
  .num { display: flex; align-items: center; gap: 6px; }
  .num :global(input) { width: 104px; text-align: right; }
  .tr { display: grid; grid-template-columns: 1.35fr 0.85fr 1fr 0.8fr; align-items: center; gap: 8px; width: 100%; min-height: 44px; padding: 0 6px; border-radius: 0;
    border-bottom: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); background: none; text-align: right; font-size: 15px; font-variant-numeric: tabular-nums; }
  .tr > :first-child { min-width: 0; text-align: left; overflow-wrap: anywhere; }
  .head { min-height: 22px; font-size: 13px; color: var(--muted); }
  button.tr.on { background: var(--field); box-shadow: inset 3px 0 var(--accent); }
  .low { color: var(--bad); font-weight: 800; }
</style>
