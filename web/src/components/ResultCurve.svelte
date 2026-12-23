<script lang="ts">
  /** The curve of the case on screen, light and small, with the scrubber that drives the specimen. All of it is in "Grafiği büyüt". */
  import type { CaseRow } from '../lib/api';
  import { app } from '../lib/store.svelte';
  import { t, tr } from '../lib/i18n.svelte';
  import { chartHeight, inUnits, linePath, readParts, readout, shownCurve, testLines, ticks, type Point } from '../lib/curve';
  import { short } from '../lib/format';
  import { heywood, isTensile, solved } from '../lib/view';

  /** loading: the 3D of the case is on its way */
  let { row, loading, onbig }: { row: CaseRow | null; loading: boolean; onbig: () => void } = $props();

  const L = 44, R = 10, T = 20, B = 28;
  let tall = $state(765);
  const H = $derived(chartHeight(tall));
  let width = $state(430);
  const look = $derived(app.look);
  const key = $derived(app.templateKey);
  const plate = $derived(key === 'plate');
  const mine = $derived(app.rows.length ? app.job : null);
  const points = $derived(row ? shownCurve(row, key) : []);

  /** dashed: the tests; for the plate the hand formula */
  const real = $derived(testLines(mine, key));
  const mean = $derived(real.mean);
  const tests = $derived<Point[][]>(plate ? [Array.from({ length: 60 }, (_, i) => 0.02 + (0.88 * i) / 59).map((x): Point => [x, heywood(x)])] : real.tests);
  const old = $derived(app.hasOverlay ? app.overlay!.curves.map((c) => inUnits(c.points, key)) : []);
  /** the plate: one point per case */
  const dots = $derived(plate ? solved(app.rows).map((r) => ({ r, at: [r.params.d / r.params.W, r.outputs.kt_net] as Point })) : []);

  const all = $derived([points, ...tests, mean ?? [], ...old, dots.map((d) => d.at)].flat());
  const x1 = $derived(all.reduce((m, p) => Math.max(m, p[0]), 0) || 1);
  const y0 = $derived(plate ? Math.floor(all.reduce((m, p) => Math.min(m, p[1]), 2) * 2) / 2 : 0);
  const y1 = $derived((all.reduce((m, p) => Math.max(m, p[1]), y0) || 1) * (plate ? 1 : 1.04));
  const x = $derived((v: number) => L + (v / x1) * (width - L - R));
  const y = $derived((v: number) => T + (1 - (v - y0) / (y1 - y0)) * (H - T - B));

  const end = $derived(plate ? 100 : points.length - 1);
  const pos = $derived(Math.min(look.pos ?? end, end));
  const said = $derived(plate ? t('%{v}', { v: pos }) : points.length ? readout(points[pos], key) : '');
  /** the point the reading is about: under the scrubber; the plate: its shown case */
  const mark = $derived(plate ? dots.find((d) => d.r === row)?.at ?? null : points[pos] ?? null);
  const parts = $derived(plate ? readParts(pos, key) : points.length ? readParts(points[pos], key) : []);
  /** room for the longest number of the curve, in digits, so nothing moves with the scrubber */
  const room = $derived(plate ? [4] : [0, 1].map((k) => points.reduce((m, p) => Math.max(m, short(p[k]).length), 0)));
  /** a curve of one point (ANSYS stopped at once) has no way to go: no scrubber, but its point is read */
  const slides = $derived(plate ? look.sceneState === 'ready' : points.length > 1);
  /** the plate's load has nothing to move yet; its place is kept */
  const waits = $derived(plate && loading);
  const nTests = $derived(real.tests.length);
  /** where the lines leave room: under a pull curve, above the falling Kt, at its right edge */
  const keyAt = $derived([plate ? width - R : L + (width - L - R) * 0.32, plate ? T + 10 : H - B - 14]);
  const thick = $derived(plate ? t('nokta: ANSYS') : t('kalın çizgi: ANSYS'));
  /** what the lines are; another run changes the scale, so then it stands under the drawing */
  const keys = $derived([...(points.length || dots.length ? [thick] : []),
    ...(plate ? [t('kesikli: Heywood (el hesabı)')] : !nTests ? [] : mean ? [t('gri kesikli: {#n} gerçek test', { n: nTests }), t('renkli kesikli: testlerin ortalaması')]
      : [t('kesikli: {#n} gerçek test', { n: nTests })])]);
  const colour = (i: number) => (key === 'notched' ? ['var(--series-2)', 'var(--series-3)'][i] ?? 'var(--muted)' : i || mean ? 'var(--muted)' : 'var(--series-2)');
</script>

<svelte:window bind:innerHeight={tall} />
<figure>
  <div bind:clientWidth={width}>
    <svg viewBox={`0 0 ${width} ${H}`} height={H} role="img" aria-label={plate ? t('Kt – d/W grafiği') : isTensile(key) ? t('Gerilme–gerinim (mühendislik)') : t('Kuvvet–uzama')}>
      <path class="axis" d={`M${L} ${T - 10}V${H - B}H${width - R}`} />
      {#each ticks(y0, y1) as v (v)}<text class="tick" x={L - 7} y={y(v) + 4} text-anchor="end">{short(v)}</text>{/each}
      {#each ticks(0, x1) as v (v)}{#if x(v) < width - 100}<text class="tick" x={x(v)} y={H - 8} text-anchor="middle">{short(v)}</text>{/if}{/each}
      <text class="tick" x={L + 7} y={T - 5}>{plate ? 'Kt' : key === 'notched' ? 'kN' : t('Mühendislik gerilmesi, MPa')}</text>
      <text class="tick" x={width - R} y={H - 8} text-anchor="end">{plate ? 'd/W' : key === 'notched' ? t('uzama, mm') : t('gerinim')}</text>
      {#each old as c, i (i)}
        <path class="old" d={linePath(c, x, y)} />
        {#if plate}{#each c as p, k (k)}<circle class="old-case" cx={x(p[0])} cy={y(p[1])} r="5" />{/each}{/if}
      {/each}
      {#each tests as c, i (i)}<path class="test" style:stroke={plate ? 'var(--muted)' : colour(i)} d={linePath(c, x, y)} />{/each}
      {#if mean}<path class="test" style:stroke="var(--series-2)" d={linePath(mean, x, y)} />{/if}
      {#if points.length}
        <path class="ansys" d={linePath(points, x, y)} />
      {/if}
      {#each dots as d (d.r)}{#if d.r !== row}<circle class="case" cx={x(d.at[0])} cy={y(d.at[1])} r="4.5" />{/if}{/each}
      {#if mark}
        <path class="guide" d={`M${L} ${y(mark[1])}H${x(mark[0])}V${H - B}`} />
        <circle class="dot" cx={x(mark[0])} cy={y(mark[1])} r="6.5" />
      {/if}
      {#if !old.length}
        {#each keys as text, i (text)}<text class="key" class:thin={text !== thick} x={keyAt[0]} text-anchor={plate ? 'end' : 'start'} y={keyAt[1] - 18 * (plate ? 0 : keys.length - 1) + 18 * i}>{text}</text>{/each}
      {/if}
    </svg>
  </div>
  {#if slides || waits}
    <input class="slide" class:waits type="range" min="0" max={end} step="1" value={pos} aria-label={plate ? t('Yük') : t('Eğri üzerinde gez')} aria-valuetext={said}
      style:--p={`${(pos / end) * 100}%`} oninput={(e) => (look.pos = Number(e.currentTarget.value))} />
  {/if}
  <div class="under">
    {#if slides || waits || points.length}
      <dl class="read" class:waits>
        {#each parts as p, i (i)}<div><dt>{p.name}</dt><dd style:min-width={`calc(${room[i]} * (1ch - 0.03em) + ${p.unit ? 38 : 0}px)`}>{p.value}{#if p.unit}<small>{p.unit}</small>{/if}</dd></div>{/each}
      </dl>
    {:else}<span></span>{/if}
    <button class="link" onclick={onbig}>{t('Grafiği büyüt')}</button>
  </div>
  {#if app.hasOverlay}
    <p>{keys.join(' · ')}</p>
    <p>{t('Gri noktalı çizgi: karşılaştırılan çalışma ({tarih})', { tarih: tr(app.overlay!.label) })}
      <button class="link" onclick={() => app.removeOverlay()}>{t('Kaldır')}</button></p>
  {/if}
</figure>

<style>
  figure { margin: 0; }
  svg { display: block; width: 100%; }
  path { fill: none; stroke-linejoin: round; stroke-linecap: round; }
  .axis { stroke: var(--muted); }
  .ansys { stroke: var(--ink); stroke-width: 3.5; }
  .test { stroke-width: 2; stroke-dasharray: 7 5; }
  .old { stroke: var(--muted); stroke-width: 2.2; stroke-dasharray: 1 5; }
  .dot { fill: var(--accent); stroke: var(--ink); stroke-width: 2; }
  .case { fill: var(--ink); }
  .old-case { fill: var(--muted); }
  /* decoration: the value it points to is written below, so --accent may stay under 3:1 */
  .guide { stroke: var(--accent); stroke-width: 1.6; stroke-dasharray: 4 4; }
  .tick { font-size: 13.5px; fill: var(--muted); }
  .key { font-size: 13px; font-weight: 700; fill: var(--ink); paint-order: stroke; stroke: var(--bg); stroke-width: 5px; stroke-linejoin: round; }
  .key.thin { font-weight: 500; fill: var(--muted); }
  .under { display: flex; justify-content: space-between; align-items: last baseline; gap: 12px; font-size: 14px; }
  .read { display: flex; align-items: last baseline; gap: 14px; margin: 2px 0 4px; }
  .waits { visibility: hidden; }
  .read div { min-width: 110px; }
  dt { font-size: 13px; font-weight: 600; color: var(--muted); }
  dd { margin: 0; font-size: 28px; font-weight: 800; line-height: 1.1; letter-spacing: -0.03em; font-variant-numeric: tabular-nums; white-space: nowrap; }
  dd small { margin-left: 5px; font-size: 15px; font-weight: 700; letter-spacing: 0; }
  p { margin: 4px 0 0; font-size: 13px; color: var(--muted); }
</style>
