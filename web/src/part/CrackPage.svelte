<script lang="ts">
  /** Where it broke → which load did it. */
  import ColourScale from '../components/ColourScale.svelte';
  import { short } from '../lib/format';
  import { lang, t } from '../lib/i18n.svelte';
  import { app } from '../lib/store.svelte';
  import { FITS, NEAR } from './crack';
  import { crack } from './crack.svelte';
  import { percent, sayCrack, wayName } from './crackWords';
  import { part } from './store.svelte';
  import { faceName } from './words';

  $effect(() => { void crack.open(); return () => crack.rest(); });
  const best = $derived(crack.best);
  const say = $derived(crack.spot && best ? sayCrack(crack.found, !!part.row?.say?.settled) : null);
  const tone = (v: number) => (v >= FITS ? 'good' : v >= NEAR ? 'amber' : 'bad');
  const newtons = (v: number) => short(Number(v.toPrecision(3)));
  const first = (s: string) => s[0].toLocaleUpperCase(lang()) + s.slice(1);
  /** faces with the same name get a number */
  const places = $derived.by(() => {
    const names = crack.places.map((q) => { const f = part.face(q.face); return f ? faceName(f) : t('Yüzey'); });
    return crack.places.map((q, i) => ({ ...q, name: names.filter((n) => n === names[i]).length > 1 ? `${names[i]} (${names.slice(0, i + 1).filter((n) => n === names[i]).length})` : names[i] }));
  });
</script>

<section class="screen" aria-label={t('Kırık dedektifi')}>
  <div class="nav"><button class="word" onclick={() => part.go('result')}>‹ {t('Sonuç')}</button></div>
  <h2 tabindex="-1">{t('Kırık dedektifi')}</h2>
  {#if crack.state === 'ready'}
    {#if !crack.spot}
      <p class="ask">{t('Parçan nereden kırıldıysa oraya dokun.')}</p>
      <p class="small">{t('Dedektif, hangi yönden gelen yükün parçayı tam orada en çok zorladığını bulur.')}</p>
    {:else if say && crack.now}
      <div role="status">
        <p class="verdict {say.tone}">{say.main}</p>
        {#each say.warn as w (w)}<p class="warn"><span aria-hidden="true">⚠</span> {w}</p>{/each}
      </div>
      <div class="nums">
        <div><b class={tone(crack.now.match)}>{percent(crack.now.match)}</b><span>{t('Kırığa uyum')}</span></div>
        {#if best.match >= NEAR}<div><b>{newtons(crack.now.force)} N</b><span>{t('Bu yönde akmayı başlatan yük')}</span></div>{/if}
      </div>
      {#if crack.now.pressed && best.match >= NEAR}<p class="warn"><span aria-hidden="true">⚠</span> {t('Bu yönde burası çekilmiyor, bastırılıyor; çatlak böyle açılmaz.')}</p>{/if}
      {#if best.match < NEAR}
        <p>{t('Yükten başka bir sebep olabilir:')}</p>
        <ul><li>{t('yük başka bir yüzeye bindi ya da oraya bir şey çarptı')}</li><li>{t('orada çizik, kaynak ya da döküm boşluğu vardı')}</li></ul>
      {:else}
        {#if !crack.found.edge}
          <p>{crack.mine >= NEAR && crack.presses(crack.solved) ? t('Girdiğin yük ({yön}) burayı çekmiyor, bastırıyor. Çatlağı ters yönden gelen yük açar.', { yön: wayName(crack.solved) })
            : crack.mine >= FITS ? t('Girdiğin yükün yönü ({yön}) bunu açıklıyor.', { yön: wayName(crack.solved) })
            : crack.mine >= 0.75 ? t('Girdiğin yükün yönü ({yön}) bunu ancak kısmen açıklıyor: o yönde buradaki gerilme, en yükseğin {v} kadarı.', { yön: wayName(crack.solved), v: percent(crack.mine) })
            : t('Girdiğin yükün yönü ({yön}) bunu açıklamıyor: o yönde buradaki gerilme, en yükseğin {v} kadarı.', { yön: wayName(crack.solved), v: percent(crack.mine) })}</p>
        {/if}
        <div class="group" role="group" aria-label={t('Şüpheliler')}>
          <h3>{t('Şüpheliler')}</h3>
          <p class="small">{t('Hesaplanmış 240 denemede ilk yön 100 seferin 65’inde, listedeki yönlerden biri 95’inde doğru çıktı. Gerçek kırık parçayla denenmedi.')}</p>
          {#each crack.found.suspects as q, i (i)}
            <button class="who" class:on={crack.chosen === i} aria-pressed={crack.chosen === i} onclick={() => crack.pick(i)}>
              <b>{first(wayName(q.dir))}</b><span>{percent(q.match)}</span>
              <i><i style:transform={`scaleX(${q.match})`}></i></i>
              <small>{q.wide < 6 ? t('{n} N ister', { n: newtons(crack.force(q.dir)) }) : t('{n} N ister, yön ±{a}° oynayabilir', { n: newtons(crack.force(q.dir)), a: q.wide })}</small>
            </button>
          {/each}
          <p class="small">{t('Aynı uyumdakilerden az yük isteyen üstte. Turuncu topu sürükleyip kendin de arayabilirsin; uyum anında değişir.')}</p>
        </div>
        <div class="group">
          <label class="check"><input type="checkbox" bind:checked={crack.map} /> <span>{t('Uyan bütün yönleri göster')}</span></label>
          {#if crack.map}<p class="small key"><i></i> {t('Turuncu noktalar: topu buralara koyarsan kırığın yeri tutuyor.')}</p>{/if}
          <label class="check"><input type="checkbox" bind:checked={crack.line} /> <span>{t('Beklenen çatlak çizgisi')}</span></label>
          {#if crack.line}<p class="small">{t('Çatlak, parçanın en çok çekildiği yöne dik açılır. Beyaz kenarlı siyah çizgi seninkine benziyorsa ipucu güçlüdür.')}</p>{/if}
        </div>
        <ColourScale kind="vonmises" max={crack.sy} />
        <p class="small">{t('Renkler, akmanın tam başladığı yükte. Şekil değişimi görünsün diye büyütüldü.')}</p>
        <button class="primary wide" disabled={part.busy || app.busy || app.calibBusy} onclick={() => crack.solve()}>{t('Bu yükü ANSYS’te çöz')}</button>
      {/if}
      <button class="word again" onclick={() => crack.clear()}>{t('Kırığı baştan işaretle')}</button>
      <p class="small">{t('Dedektif, yükün parçaya girdiğin yüzeyden ve bir kerede bindiğini varsayar. Aynı yer, daha küçük bir yükün binlerce kez binmesiyle de kırılmış olabilir; yön çoğunlukla aynı çıkar.')}</p>
    {/if}
    {#if places.length}
      <div class="group" role="group" aria-label={t('Kırılmaya en yatkın yerler')}>
        <h3>{t('Kırılmaya en yatkın yerler')}</h3>
        <p class="small">{t('Parçaya dokunmak yerine buradan da seçebilirsin.')}</p>
        <div class="pills">{#each places as q (q.name)}<button onclick={() => crack.put(q.at, true)}>{q.name}</button>{/each}</div>
      </div>
    {/if}
  {:else if crack.state === 'failed'}<p class="err" role="alert">{t('Canlı veriler açılamadı.')}</p>
    <button class="primary wide" onclick={() => void crack.open()}>{t('Yeniden dene')}</button>
  {:else}<p class="small" role="status">{t('Hazırlanıyor…')}</p>{/if}
</section>

<style>
  p, ul { margin: 0; line-height: 1.45; }
  ul { padding-left: 20px; }
  .ask, .verdict { font-size: 19px; font-weight: 700; line-height: 1.35; }
  .bad { color: var(--bad); }
  .amber, .warn { color: var(--warn); }
  .good { color: var(--ok); }
  .warn { margin-top: 6px; font-size: 14px; font-weight: 700; }
  .nums { position: sticky; z-index: 1; top: 0; padding: 6px 0; background: var(--bg); display: grid; grid-template-columns: 1fr 1.4fr; gap: 10px; }
  .nums b { display: block; font-size: 28px; font-weight: 800; letter-spacing: -0.02em; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .nums span { display: block; font-size: 13px; color: var(--muted); }
  .screen :global(:is(button, input)) { scroll-margin-top: 84px; }
  h3 { margin: 0; font-size: 16px; font-weight: 700; }
  .group { display: grid; gap: 6px; padding-top: 6px; }
  .who { display: grid; grid-template-columns: 1fr auto; align-items: center; gap: 5px 10px; min-height: 64px; padding: 9px 12px; border: 1.5px solid var(--line); border-radius: 12px; background: none; text-align: left; font-size: 16px; font-variant-numeric: tabular-nums; }
  .who.on, .who.on:hover:not(:disabled) { border-color: var(--accent-ink); background: var(--tint); }
  .who > span { font-weight: 800; }
  .who > i { height: 5px; border-radius: 3px; background: var(--field); overflow: hidden; }
  .who > i > i { display: block; height: 100%; background: var(--accent); transform-origin: 0 50%; }
  .who small { font-size: 13px; color: var(--muted); }
  .check { display: flex; align-items: center; gap: 10px; min-height: 44px; font-size: 15px; font-weight: 600; cursor: pointer; }
  .check input { width: 20px; height: 20px; min-height: 0; accent-color: var(--accent); }
  .key i { display: inline-block; width: 10px; height: 10px; margin-right: 4px; border-radius: 50%; background: #ff6b2c; }
  .again { align-self: center; }
  .pills { display: flex; flex-wrap: wrap; gap: 8px; }
  .pills button { min-height: 44px; padding: 8px 14px; border-radius: 12px; background: var(--field); font-size: 15px; font-weight: 700; }
</style>
