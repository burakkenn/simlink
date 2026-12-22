<script module lang="ts">
  /** Where the plot is in its box (px) and what it shows (strain in %, stress in MPa). */
  export interface PlotArea { left: number; top: number; width: number; height: number; x: [number, number]; y: [number, number] }
</script>

<script lang="ts">
  /** The E range on the curve: its piece in orange and a handle at each end. */
  import { linePath } from '../../lib/curve';
  import { t } from '../../lib/i18n.svelte';
  import { clampRange, type Handle, type Range } from '../lib/range';
  import { apart, dragRange, keyRange, piece, stressAt } from '../lib/rangeDrag';

  let { area, strain, stress, value, auto, max, dragging = $bindable(false), onchange }: {
    area: PlotArea;
    strain: number[];
    stress: number[];
    /** null: automatic, the handles stand at `auto` */
    value: Range | null;
    auto: Range;
    max: number;
    dragging?: boolean;
    onchange: (r: Range | null) => void;
  } = $props();

  const NAMES: Record<Handle, string> = { lo: 'Aralık başlangıcı (MPa)', hi: 'Aralık sonu (MPa)' };
  /** a finger needs a larger place than a mouse; handles closer than this are held apart */
  const hit = window.matchMedia('(any-pointer: coarse)').matches ? 44 : 28;

  const range = $derived(clampRange(value ?? auto, max));
  const px = $derived((e: number) => area.left + ((e * 100 - area.x[0]) / (area.x[1] - area.x[0])) * area.width);
  const py = $derived((s: number) => area.top + ((area.y[1] - s) / (area.y[1] - area.y[0])) * area.height);
  const line = $derived(linePath(piece(strain, stress, range), px, py));

  const ends = $derived(range.map((s) => stressAt(strain, stress, s) ?? [0, 0]));
  /** outside what the zoom shows a handle would stand on the wrong place: it is not drawn */
  const seen = $derived(ends.map(([e, s]) => e * 100 >= area.x[0] && e * 100 <= area.x[1] && s >= area.y[0] - 1e-9 && s <= area.y[1]));
  const heights = $derived.by(() => {
    const [lo, hi] = ends.map((p) => py(p[1]));
    return seen[0] && seen[1] ? apart(lo, hi, hit, area.top, area.top + area.height) : [lo, hi];
  });

  /** the one with the keyboard stays, at the edge, when the keys take it out of the zoomed part */
  let focused = $state<Handle | null>(null);
  const at = (v: number, from: number, size: number) => Math.min(Math.max(v, from), from + size);

  /** the handle in the hand, where it was taken, and the range to go back to */
  let held = $state<{ id: number; handle: Handle; y: number; stress: number; before: Range | null } | null>(null);

  function take(e: PointerEvent & { currentTarget: HTMLElement }, handle: Handle) {
    if (e.button !== 0 || held) return;
    e.preventDefault(); // no text selection
    e.currentTarget.setPointerCapture(e.pointerId);
    e.currentTarget.focus({ preventScroll: true });
    held = { id: e.pointerId, handle, y: e.clientY, stress: range[handle === 'lo' ? 0 : 1], before: value };
    dragging = true;
  }
  function move(e: PointerEvent) {
    if (!held || e.pointerId !== held.id) return;
    const next = dragRange(range, held.handle, held.stress + ((held.y - e.clientY) / area.height) * (area.y[1] - area.y[0]), max);
    if (next[0] !== range[0] || next[1] !== range[1]) onchange(next);
  }
  function drop(e: PointerEvent) {
    if (held && e.pointerId === held.id) end(false);
  }
  /** back: the range is again what it was when the handle was taken */
  function end(back: boolean) {
    if (!held) return;
    const { before } = held;
    held = null;
    dragging = false;
    if (back && (value?.[0] !== before?.[0] || value?.[1] !== before?.[1])) onchange(before);
  }
  function onkeydown(e: KeyboardEvent, handle: Handle) {
    if (held) return;
    const next = keyRange(range, handle, e, max);
    if (!next) return;
    e.preventDefault();
    if (next[0] !== range[0] || next[1] !== range[1]) onchange(next);
  }
  /** Escape during a drag belongs to the drag alone (the page behind it stays open). */
  function onEscape(e: KeyboardEvent) {
    if (!held || e.key !== 'Escape') return;
    e.preventDefault();
    e.stopImmediatePropagation();
    end(true);
  }
  $effect(() => () => { dragging = false; });
</script>

<svelte:window onkeydowncapture={onEscape} />

<svg class="piece" aria-hidden="true" style:clip-path={`inset(${area.top}px calc(100% - ${area.left + area.width}px) calc(100% - ${area.top + area.height}px) ${area.left}px)`}>
  <path d={line} />
</svg>
{#each ['lo', 'hi'] as const as handle, i (handle)}
  <div class="handle" class:held={held?.handle === handle} role="slider" tabindex="0" style:display={seen[i] || held?.handle === handle || focused === handle ? null : 'none'}
    aria-label={t(NAMES[handle])} aria-orientation="vertical" aria-valuemin={0} aria-valuemax={max} aria-valuenow={range[i]} aria-valuetext={`${range[i]} MPa`}
    style:left={`${at(px(ends[i][0]), area.left, area.width)}px`} style:top={`${at(heights[i], area.top, area.height)}px`} style:--hit={`${hit}px`}
    onpointerdown={(e) => take(e, handle)} onpointermove={move} onpointerup={drop} onpointercancel={() => end(true)} onlostpointercapture={drop}
    onfocus={() => (focused = handle)} onblur={() => (focused = null)} onkeydown={(e) => onkeydown(e, handle)}>
    <span class="knob"></span><span class="value" aria-hidden="true">{range[i]} MPa</span>
  </div>
{/each}

<style>
  .piece { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }
  path { fill: none; stroke: var(--accent); stroke-width: 7; stroke-linejoin: round; }
  .handle { position: absolute; z-index: 4; width: var(--hit); height: var(--hit); margin: calc(var(--hit) / -2); display: grid; place-items: center;
    border-radius: 50%; cursor: grab; touch-action: none; user-select: none; }
  .handle.held { cursor: grabbing; z-index: 5; }
  .handle:focus-visible { outline: none; }
  .knob { width: 22px; height: 22px; border: 2px solid var(--ink); border-radius: 50%; background: var(--accent); }
  .handle:focus-visible .knob { outline: 3px solid var(--ink); outline-offset: 3px; }
  /* seen while the range is being set: at rest the row "E hesap aralığı" shows the numbers */
  .value { position: absolute; left: calc(50% + 20px); padding: 0 4px; border-radius: 6px; background: var(--bg); font-size: 16px; font-weight: 800; white-space: nowrap;
    font-variant-numeric: tabular-nums; pointer-events: none; opacity: 0; transition: opacity 120ms; }
  .handle:is(:hover, :focus-visible, .held) .value { opacity: 1; }
</style>
