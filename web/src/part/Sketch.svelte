<script lang="ts">
  /** The part cut through: what is there, what comes on (green) and what goes away (red), with its sizes. */
  import { size } from './sizes.svelte';
  import { t } from '../lib/i18n.svelte';
  import type { Dim } from './api';
  let { body, plus = [], minus = [], dims, box, label, gone = false }: { body: number[][][]; plus?: number[][][]; minus?: number[][][]; dims: Dim[]; box: number[]; label: string; gone?: boolean } = $props();
  const id = $props.id();
  const [left, low, w, h] = $derived(box), k = $derived(w / 168); // one pixel on screen
  const text = (d: Dim) => (d.kind !== 'r' ? `${size(d.size)} mm` : !d.round ? `Ø${size(d.size)}` : d.size ? `R${size(d.size)}` : t('keskin'));
  const Y = (v: number) => 2 * low + h - v;
  const path = (loops: number[][][]) => loops.map((l) => 'M' + l.map(([x, y]) => `${x} ${Y(y).toFixed(2)}`).join('L') + 'Z').join('');
  const head = (x: number, y: number, dx: number, dy: number) => `M${x} ${y}l${(-dx * 8 - dy * 3.5) * k} ${(-dy * 8 + dx * 3.5) * k}l${dy * 7 * k} ${-dx * 7 * k}Z`;
</script>

<svg viewBox={`${left} ${low} ${w} ${h}`} role="img" aria-label={label} style:font-size={`${14 * k}px`} style:--k={k}>
  <defs><pattern id={`${id}-h`} width={6 * k} height={6 * k} patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width={2.5 * k} height={6 * k} class="stripe" /></pattern></defs>
  <path class="body" d={path(body)} fill-rule="evenodd" />
  {#if minus.length}<path class="minus" class:gone d={path(minus)} fill-rule="evenodd" fill={gone ? 'none' : `url(#${id}-h)`} />{/if}
  {#if plus.length}<path class="plus" d={path(plus)} fill-rule="evenodd" />{/if}
  {#each dims as d}
    {#if d.kind === 'v'}
      <path class="line" d={`M${d.at} ${Y(d.a) + 27 * k}V${Y(d.a)}M${d.at} ${Y(d.b)}V${Y(d.b) - 27 * k}`} /><path class="tip" d={head(d.at, Y(d.a), 0, -1) + head(d.at, Y(d.b), 0, 1)} />
      <text x={d.at} y={d.b + 50 * k > low + h ? Y(d.a) + 44 * k : Y(d.b) - 34 * k} text-anchor="middle">{text(d)}</text>
    {:else if d.kind === 'h'}
      <path class="line" d={`M${d.b} ${Y(d.at)}H${d.b + 27 * k}`} /><path class="tip" d={head(d.b, Y(d.at), -1, 0)} /><path class="line" d={`M${d.a - 27 * k} ${Y(d.at)}H${d.a}`} /><path class="tip" d={head(d.a, Y(d.at), 1, 0)} />
      {@const flip = d.b + 88 * k > left + w}
      <text x={flip ? d.a - 32 * k : d.b + 32 * k} y={Y(d.at) + 5 * k} text-anchor={flip ? 'end' : 'start'}>{text(d)}</text>
    {:else if d.kind === 'r'}
      <path class="line" d={`M${d.x + 4 * k * d.dx} ${Y(d.y) - 4 * k * d.dy}L${d.x + 24 * k * d.dx} ${Y(d.y) - 24 * k * d.dy}`} /><path class="tip" d={head(d.x + 3 * k * d.dx, Y(d.y) - 3 * k * d.dy, -0.71 * d.dx, 0.71 * d.dy)} />
      <text x={d.x + 27 * k * d.dx} y={Y(d.y) - (d.dy > 0 ? 24 : -34) * k} text-anchor={d.dx > 0 ? 'start' : 'end'}>{text(d)}</text>
    {:else if d.kind === 'len'}
      <path class="line" d={`M${d.a} ${Y(d.at)}H${d.b}`} /><path class="tip" d={head(d.a, Y(d.at), -1, 0) + head(d.b, Y(d.at), 1, 0)} />
      <text x={(d.a + d.b) / 2} y={Y(d.at) + 16 * k} text-anchor="middle">{text(d)}</text>
    {:else}
      <path class="line" d={`M${d.at} ${Y(d.a)}V${Y(d.b)}`} /><path class="tip" d={head(d.at, Y(d.a), 0, 1) + head(d.at, Y(d.b), 0, -1)} />
      <text x={d.at + 6 * k} y={Y((d.a + d.b) / 2) + 5 * k} text-anchor="start">{text(d)}</text>
    {/if}
  {/each}
</svg>

<style>
  svg { display: block; width: 100%; height: auto; }
  .body { fill: #8d9c9a; }
  .plus { fill: #2fd08c; stroke: #2fd08c; stroke-width: calc(2px * var(--k)); stroke-linejoin: round; }
  .minus { stroke: #ff6b6b; stroke-width: calc(1.5px * var(--k)); }
  .gone { stroke-dasharray: calc(4px * var(--k)) calc(3px * var(--k)); }
  .stripe { fill: #ff6b6b; }
  .line { fill: none; stroke: var(--ink); stroke-width: calc(1.5px * var(--k)); }
  .tip { fill: var(--ink); }
  text { fill: var(--ink); font-weight: 800; }
</style>
