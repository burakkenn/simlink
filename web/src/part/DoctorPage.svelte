<script lang="ts">
  /** What weakens the part, and what each small change does about it. */
  import ColourScale from '../components/ColourScale.svelte';
  import { onMount, tick } from 'svelte';
  import { short } from '../lib/format';
  import { t, tr } from '../lib/i18n.svelte';
  import { app } from '../lib/store.svelte';
  import { doctor, type Row } from './doctor.svelte';
  import { careOf, changeText, howOf, nameOf, placeOf, sizeOf, weakOf, whyOf } from './doctorWords';
  import { KEEPS } from '../helper/cards';
  import Sketch from './Sketch.svelte';
  import { part } from './store.svelte';
  import { massText } from './words';

  onMount(() => { void doctor.open(part.doctorKey); });
  const q = $derived(doctor.pick), now = $derived(doctor.now), here = $derived(doctor.shown ?? doctor.now!), file = $derived(doctor.file);
  const weak = $derived(file && weakOf(file.weak));
  const rho = $derived(part.job?.part?.setup.material.rho ?? null);
  /** grams, or cm³ without a density */
  const heavy = (v: number) => (v / 1000) * (rho ?? 1);
  const mass = (v: number) => (rho ? massText(heavy(v)) : `${short(heavy(v))} cm³`);
  const other = (f: (r: Row) => string) => (q ? t(doctor.look !== 'before' ? ', önce {v}' : ', sonra {v}', { v: f(doctor.look !== 'before' ? now! : q) }) : '');
  const more = (r: Row) => { const d = r.volume - now!.volume; return Math.abs(d) < 0.004 * now!.volume ? t('aynı') : `${d > 0 ? '+' : '−'}${mass(Math.abs(d))}`; };
  const said = (r: Row, k: 'old' | 'new') => r.changes.map((c) => `${placeOf(c, part.view!, doctor.all)} ${sizeOf(c, c[k])}`).join(', ');
  /** the row that was pressed stays under the finger while the open one above it closes */
  async function open(e: MouseEvent, i: number) {
    const el = e.currentTarget as HTMLElement, at = el.getBoundingClientRect().top;
    doctor.choose(i);
    await tick();
    let box = el.parentElement;
    while (box && !(box.scrollHeight > box.clientHeight + 1 && /auto|scroll/.test(getComputedStyle(box).overflowY))) box = box.parentElement;
    (box ?? document.scrollingElement)?.scrollBy(0, el.getBoundingClientRect().top - at);
  }
</script>

{#snippet rows(list: Row[], state: '' | 'dim' | 'no')}
  {#each list as r (r.i)}
    {@const form = doctor.forms[r.i]}
    <button class="row {state}" class:on={r.i === doctor.id} aria-expanded={r.i === doctor.id} onclick={(e) => open(e, r.i)}>
      <span class="what"><b>{nameOf(r, part.view!, doctor.all)}</b><span>{#each r.changes as c, k (k)}{k ? ', ' : ''}<i>{changeText(c)}</i>{/each}</span></span>
      <b class="f">{r.settled ? '' : '≈ '}{short(doctor.factor(r))}</b>
      <span class="g">{more(r)}</span>
      <span class="bar" aria-hidden="true"><i style:width={`${Math.min(100, (100 * r.s) / file!.yield)}%`}></i><u style:left={`${Math.min(100, (100 * now!.s) / file!.yield)}%`}></u></span>
    </button>
    {#if r.i === doctor.id}
      <div class="open">
        {#if form?.draw}
          <div class="pair">
            <figure><figcaption>{t('Eski hâli')}</figcaption><Sketch body={form.draw.old} minus={form.draw.minus} dims={form.draw.dims[0]} box={form.draw.box} label={`${t('Eski hâli')}: ${said(r, 'old')}`} /></figure>
            <figure><figcaption>{t('Yeni hâli')}</figcaption><Sketch body={form.draw.new} plus={form.draw.plus} minus={form.draw.minus} gone dims={form.draw.dims[1]} box={form.draw.box} label={`${t('Yeni hâli')}: ${said(r, 'new')}`} /></figure>
          </div>
        {/if}
        {#if form}<p class="legend">{form.draw ? t(form.draw.from === 'top' ? 'Üstten kesit' : 'Yandan kesit') : ''}{#if form.add}<span><i class="g1"></i>{t('eklenen')}</span>{/if}{#if form.gone}<span><i class="r1"></i>{t('alınan')}</span>{/if}</p>{/if}
        <ul>{#each r.changes as c, k (k)}<li><b>{placeOf(c, part.view!, doctor.all)}: {sizeOf(c, c.old)} → {sizeOf(c, c.new)}</b><span>{howOf(c)}</span></li>{/each}</ul>
        <p>{whyOf(r, now!)}</p>
        {#each careOf(r) as w (w)}<p class="warn"><span aria-hidden="true">⚠</span> {w}</p>{/each}
        <button class="primary wide" disabled={part.busy} onclick={() => part.useSizes(r.sizes)}>{t('Bu değişikliği uygula')}</button>
        <p class="small">{t('Parça bu ölçüye geçer ve Ölçüler ekranı açılır. Dosyan değişmez, oradan geri alabilirsin.')}</p>
      </div>
    {/if}
  {/each}
{/snippet}

<section class="screen" aria-label={t('Parça doktoru')}>
  <div class="nav"><button class="word" onclick={() => part.go('result')}>‹ {t('Sonuç')}</button></div>
  <h2 tabindex="-1">{t('Parça doktoru')}</h2>
  {#if file && now && weak}
    <p class="verdict">{t('Zayıf yer: {yer}.', { yer: weak.where })}</p>
    <p class="small why">{weak.why}</p>
    {#if file.keep?.length}<p class="small why">{t('Yardımcıya söylediğin şart: {ne}.', { ne: file.keep.map((k) => t(KEEPS[k])).join(', ') })}</p>{/if}
    <div class="two" role="group" aria-label={t('Ne istiyorsun?')}>
      <button class="pill" class:on={doctor.goal === 'strong'} aria-pressed={doctor.goal === 'strong'} onclick={() => doctor.aim('strong')}>{t('Güçlendir')}</button>
      <button class="pill" class:on={doctor.goal === 'light'} aria-pressed={doctor.goal === 'light'} onclick={() => doctor.aim('light')}>{t('Hafiflet')}</button>
    </div>
    <div class="nums">
      <div><b>{short(doctor.factor(here))}</b><span>{t('Güvenlik')}{other((r) => short(doctor.factor(r)))}</span></div>
      <div><b>{short(here.s)} MPa</b><span>{t('Gerilme')}{other((r) => short(r.s))}</span></div>
      <div><b>{mass(here.volume)}</b><span>{rho ? t('Kütle') : t('Hacim')}{other((r) => short(heavy(r.volume) / (rho && heavy(here.volume) >= 1000 ? 1000 : 1)))}</span></div>
    </div>
    {#if doctor.goal === 'light'}
      <div>
        <label class="load" for="least"><span>{t('En düşük güvenlik')}</span><span>{short(doctor.least)}</span></label>
        <input id="least" class="slide" type="range" min="1" max="5" step="0.1" value={doctor.least} style:--p={`${(100 * (doctor.least - 1)) / 4}%`} oninput={(e) => doctor.bound(Number(e.currentTarget.value))} />
      </div>
    {/if}
    <div class="list">
      <p class="small key">{doctor.goal === 'strong' ? t('En sağlamı en üstte.') : t('En hafifi en üstte.')} {t('Çubuk gerilmedir, sonu akma sınırı. Çizgi parçanın şimdiki hâli.')}</p>
      <div class="head" aria-hidden="true"><span>{t('Değişiklik')}</span><span>{t('Güvenlik')}</span><span>{rho ? t('Kütle') : t('Hacim')}</span></div>
      {#if doctor.goal === 'strong'}
        {#if doctor.strong.length}{@render rows(doctor.strong, '')}{:else}<p class="none">{t('Denenen değişikliklerin hiçbiri parçayı belirgin güçlendirmiyor.')}</p>{/if}
        {#if doctor.idle.length}<details><summary>{t('Güçlendirmeyenler ({n})', { n: doctor.idle.length })}</summary>{@render rows(doctor.idle, 'dim')}</details>{/if}
      {:else}
        {#if doctor.fit.length}{@render rows(doctor.fit, '')}{:else}<p class="none">{t('Bu güvenlikte daha hafif bir seçenek yok. Sınırı düşür ya da önce parçayı güçlendir.')}</p>{/if}
        {#if doctor.unfit.length}<details><summary>{t('Güvenliği yetmeyenler ({n})', { n: doctor.unfit.length })}</summary>{@render rows(doctor.unfit, 'no')}</details>{/if}
      {/if}
    </div>
    {#if doctor.stage?.scene}<ColourScale kind="vonmises" max={doctor.stage.scene.max.vonmises} />{/if}
    <p class="small">{t('Her satır ANSYS’te ayrı çözüldü ({n} çözüm, {m} dakika).', { n: file.tries.length, m: Math.max(1, Math.round(file.seconds / 60)) })}{file.left_out ? ` ${t('Parçaya uymayan ya da çözülemeyen {n} deneme listede yok.', { n: file.left_out })}` : ''}</p>
    {#if !file.whole}
      <p class="small">{t('Yarıda durduruldu; denenmeyen değişiklikler var.')}</p>
      <button class="word again" disabled={part.busy || app.busy || app.calibBusy} onclick={() => part.askDoctor(true, file.keep)}>{t('Baştan dene')}</button>
    {/if}
  {:else if !doctor.failed}<p class="small" role="status">{t('Hazırlanıyor…')}</p>{/if}
  {#if doctor.failed}<p class="err" role="alert">{t('3D sonuç açılamadı.')}</p>{/if}
  {#if part.error}<p class="err" role="alert">{tr(part.error)}</p>{/if}
</section>

<style>
  .verdict { font-size: 18px; font-weight: 700; line-height: 1.4; }
  .why { margin-top: -8px !important; font-size: 14px !important; line-height: 1.45; }
  .two { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .pill { min-height: 46px; border-radius: 12px; background: var(--field); font-size: 16px; font-weight: 700; }
  .pill.on, .pill.on:hover:not(:disabled) { background: var(--ink); color: var(--bg); }
  .nums { position: sticky; z-index: 1; top: 0; padding: 6px 0; background: var(--bg); display: grid; grid-template-columns: 0.9fr 1.1fr 0.9fr; gap: 10px; }
  .nums::after { content: ''; position: absolute; inset: 100% 0 auto; height: 12px; background: linear-gradient(var(--bg), transparent); pointer-events: none; }
  .nums span { display: block; font-size: 13px; color: var(--muted); }
  .nums b { display: block; font-size: 24px; font-weight: 800; letter-spacing: -0.02em; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .screen :global(:is(button, input)) { scroll-margin-top: 84px; }
  .load { display: flex; justify-content: space-between; font-size: 16px; font-weight: 700; }
  .slide { height: 44px; }
  .head, .row { display: grid; grid-template-columns: minmax(0, 1fr) 66px 62px; column-gap: 8px; width: 100%; text-align: right; }
  .head { padding: 0 10px 4px; font-size: 13px; color: var(--muted); }
  .head > :first-child, .what { text-align: left; }
  .row { align-items: center; padding: 9px 10px 11px; border-radius: 10px; background: none; font-size: 15px; font-variant-numeric: tabular-nums; }
  .row.on, .row.on:hover:not(:disabled) { background: var(--field); outline: 2px solid var(--ink); outline-offset: -2px; }
  .what b, .what span { display: block; line-height: 1.35; }
  .what span, .g { color: var(--muted); font-size: 14px; }
  .what i { font-style: normal; white-space: nowrap; }
  .f { font-size: 18px; font-weight: 800; }
  .bar { position: relative; grid-column: 1 / -1; height: 5px; margin-top: 7px; border-radius: 3px; background: color-mix(in srgb, var(--ink) 16%, transparent); }
  .bar i { display: block; height: 100%; border-radius: 3px; background: var(--ok); transition: width 200ms var(--ease-out); }
  .dim .bar i { background: var(--off); }
  .no .bar i { background: var(--bad); }
  .no .f { color: var(--bad); }
  .bar u { position: absolute; top: -3px; width: 2px; height: 11px; margin-left: -1px; background: var(--ink); }
  summary { min-height: 44px; padding: 12px 10px; font-size: 15px; font-weight: 700; color: var(--muted); cursor: pointer; }
  .again { align-self: flex-start; }
  .list .key { margin: 0 10px 10px; }
  .none { padding: 8px 10px; font-size: 15px; line-height: 1.45; }
  .open { display: grid; gap: 10px; margin: 6px 0 14px; padding: 0 10px; font-size: 15px; line-height: 1.5; }
  .pair { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  figure { margin: 0; padding: 8px 8px 10px; border-radius: 12px; background: var(--field); }
  figure :global(svg) { max-width: 230px; margin-inline: auto; }
  figcaption { margin-bottom: 4px; font-size: 14px; font-weight: 700; }
  .legend { display: flex; flex-wrap: wrap; gap: 4px 14px; font-size: 13px; color: var(--muted); }
  .legend span { display: inline-flex; align-items: center; gap: 6px; }
  .legend i { width: 12px; height: 12px; border-radius: 3px; }
  .g1 { background: #2fd08c; } .r1 { background: #ff6b6b; }
  .open ul { display: grid; gap: 6px; margin: 0; padding: 0; list-style: none; }
  .open li b, .open li span { display: block; }
  .open li span { color: var(--muted); }
  .warn { color: var(--warn); font-size: 14px; font-weight: 700; line-height: 1.4; }
</style>
