<script lang="ts">
  /** The curve of the case on screen, light and small, with the scrubber that drives the specimen. All of it is in "Grafiği büyüt". */
  import type { CaseRow } from '../lib/api';
  import { app } from '../lib/store.svelte';
  import { t, tr } from '../lib/i18n.svelte';
  import { inUnits, linePath, readout, shownCurve, testLines, ticks, type Point } from '../lib/curve';
  import { short } from '../lib/format';
  import { heywood, isTensile, solved } from '../lib/view';

  let { row, onbig }: { row: CaseRow | null; onbig: () => void } = $props();

  const H = 156, L = 40, R = 10, T = 18, B = 26;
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
  const slides = $derived(plate ? look.sceneState === 'ready' : points.length > 1);
  const nTests = $derived(real.tests.length);
  /** where the lines leave room: under a pull curve, above the falling Kt */
  const keyAt = $derived([L + (width - L - R) * (plate ? 0.45 : 0.32), plate ? T + 10 : H - B - 14]);
  const thick = $derived(plate ? t('nokta: ANSYS') : t('kalın çizgi: ANSYS'));
  /** what the lines are; another run changes the scale, so then it stands under the drawing */
  const keys = $derived([...(points.length || dots.length ? [thick] : []),
    ...(plate ? [t('kesikli: Heywood (el hesabı)')] : !nTests ? [] : mean ? [t('gri kesikli: {#n} gerçek test', { n: nTests }), t('renkli kesikli: testlerin ortalaması')]
      : [t('kesikli: {#n} gerçek test', { n: nTests })])]);
  const colour = (i: number) => (key === 'notched' ? ['var(--series-2)', 'var(--series-3)'][i] ?? 'var(--muted)' : i || mean ? 'var(--muted)' : 'var(--series-2)');
</script>

<figure>
  <div bind:clientWidth={width}>
    <svg viewBox={`0 0 ${width} ${H}`} height={H} role="img" aria-label={plate ? t('Kt – d/W grafiği') : isTensile(key) ? t('Gerilme–gerinim (mühendislik)') : t('Kuvvet–uzama')}>
      <path class="axis" d={`M${L} ${T - 10}V${H - B}H${width - R}`} />
      {#each ticks(y0, y1) as v (v)}<text class="tick" x={L - 7} y={y(v) + 4} text-anchor="end">{short(v)}</text>{/each}
      {#each ticks(0, x1) as v (v)}{#if x(v) < width - 100}<text class="tick" x={x(v)} y={H - 8} text-anchor="middle">{short(v)}</text>{/if}{/each}
      <text class="tick" x={L + 7} y={T - 5}>{plate ? 'Kt' : key === 'notched' ? 'kN' : 'MPa'}</text>
      <text class="tick" x={width - R} y={H - 8} text-anchor="end">{plate ? 'd/W' : key === 'notched' ? t('uzama, mm') : t('gerinim')}</text>
      {#each old as c, i (i)}
        <path class="old" d={linePath(c, x, y)} />
        {#if plate}{#each c as p, k (k)}<circle class="old-case" cx={x(p[0])} cy={y(p[1])} r="5" />{/each}{/if}
      {/each}
      {#each tests as c, i (i)}<path class="test" style:stroke={plate ? 'var(--muted)' : colour(i)} d={linePath(c, x, y)} />{/each}
      {#if mean}<path class="test" style:stroke="var(--series-2)" d={linePath(mean, x, y)} />{/if}
      {#if points.length}
        <path class="ansys" d={linePath(points, x, y)} />
        <circle class="dot" cx={x(points[pos][0])} cy={y(points[pos][1])} r="6.5" />
      {/if}
      {#each dots as d (d.r)}<circle class={d.r === row ? 'dot' : 'case'} cx={x(d.at[0])} cy={y(d.at[1])} r={d.r === row ? 6.5 : 4.5} />{/each}
      {#if !old.length}
        {#each keys as text, i (text)}<text class="key" class:thin={text !== thick} x={keyAt[0]} y={keyAt[1] - 18 * (plate ? 0 : keys.length - 1) + 18 * i}>{text}</text>{/each}
      {/if}
    </svg>
  </div>
  {#if slides}
    <input class="slide" type="range" min="0" max={end} step="1" value={pos} aria-label={plate ? t('Yük') : t('Eğri üzerinde gez')} aria-valuetext={said}
      style:--p={`${(pos / end) * 100}%`} oninput={(e) => (look.pos = Number(e.currentTarget.value))} />
  {/if}
  <div class="under">
    <span class="said">{#if slides}{plate ? `${t('Yük')} ${said}` : said}{/if}</span>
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
  .tick { font-size: 12.5px; fill: var(--muted); }
  .key { font-size: 13px; font-weight: 700; fill: var(--ink); paint-order: stroke; stroke: var(--bg); stroke-width: 5px; stroke-linejoin: round; }
  .key.thin { font-weight: 500; fill: var(--muted); }
  .under { display: flex; justify-content: space-between; gap: 12px; font-size: 14px; }
  .said { font-weight: 700; font-variant-numeric: tabular-nums; }
  p { margin: 4px 0 0; font-size: 13px; color: var(--muted); }
</style>
