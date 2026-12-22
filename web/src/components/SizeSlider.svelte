<script lang="ts">
  /** One main size: name, where the value came from, a slider and the same value as a number that can be typed. */
  import NumberBox from './NumberBox.svelte';
  import { symHtml } from '../lib/sym';
  import { t, tr } from '../lib/i18n.svelte';
  import type { ParamSpec } from '../lib/api';
  import { nudge, sliderRange, sliderStep, snap, type Range } from '../lib/mainSizes';

  interface Props {
    spec: ParamSpec;
    value: number;
    badge?: { text: string; warn: boolean } | null;
    /** already in the language of the screen */
    error?: string | null;
    /** how many values the sweep tries for this size; null: it is not swept */
    swept?: number | null;
    onchange: (v: number) => void;
    /** opens the page of the sweep */
    onsweep?: () => void;
  }
  let { spec, value, badge = null, error = null, swept = null, onchange, onsweep }: Props = $props();

  let slider: HTMLInputElement;
  const step = $derived(sliderStep(spec));
  /** the range from when the slider was taken, so it does not move under the thumb */
  let held = $state<Range | null>(null);
  const range = $derived<Range>(held ? [Math.min(held[0], value), Math.max(held[1], value)] : sliderRange(spec, value));
  const full = $derived(range[1] > range[0] ? ((value - range[0]) / (range[1] - range[0])) * 100 : 0);
  const name = $derived(tr(spec.label));

  $effect(() => { // the limits first: the browser cuts a value to the limits it has at that moment
    slider.min = String(range[0]);
    slider.max = String(range[1]);
    slider.value = String(value);
  });

  function set(v: number) {
    if (v !== value) onchange(v);
    slider.value = String(v); // the thumb stands on the round number too
  }

  function onkeydown(e: KeyboardEvent) {
    if (e.ctrlKey || e.altKey || e.metaKey) return;
    const n = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1, PageUp: 10, PageDown: -10 }[e.key];
    if (n) set(nudge(value, n, step, range));
    else if (e.key === 'Home' || e.key === 'End') set(snap(range[e.key === 'Home' ? 0 : 1], step, range));
    else return;
    e.preventDefault();
  }
</script>

<div class="size" class:bad={!!error}>
  <div class="top">
    <span class="name">{@html symHtml(name)}</span>
    {#if swept !== null}<button class="from sweep" onclick={onsweep}>{t('{#n} değer denenecek', { n: swept })} ›</button>
    {:else if badge}<span class="from" class:warn={badge.warn}>{tr(badge.text)}</span>{/if}
    <span class="num"><NumberBox label={name} invalid={!!error} {value} onchange={(v) => { if (v !== null) onchange(v); }} />{#if spec.unit !== '-'}<span>{spec.unit}</span>{/if}</span>
  </div>
  <input bind:this={slider} type="range" step="any" aria-label={name} aria-valuetext={`${value} ${spec.unit}`} disabled={swept !== null} style:--p={`${full}%`}
    onfocus={() => (held = range)} onblur={() => (held = null)} {onkeydown}
    oninput={(e) => set(snap(Number(e.currentTarget.value), step, range))} />
  {#if error}<p class="err" role="alert">{@html symHtml(error)}</p>{/if}
</div>

<style>
  .size { display: flex; flex-direction: column; }
  .top { display: flex; flex-wrap: wrap; align-items: baseline; gap: 0 10px; }
  .name { font-size: 16px; font-weight: 700; }
  .from { font-size: 14px; color: var(--muted); }
  .from.warn { color: var(--warn); }
  .sweep { padding: 2px 0; border-radius: 4px; background: none; color: var(--ink); font-weight: 600; text-decoration: underline; text-underline-offset: 3px; }
  .sweep:hover:not(:disabled) { background: none; text-decoration-thickness: 2px; }
  .num { display: inline-flex; align-items: baseline; gap: 5px; margin-left: auto; font-size: 16px; font-weight: 700; }
  .num :global(input) { width: 5.2em; padding: 1px 6px; border: 0; border-bottom: 1px solid var(--muted); border-radius: 6px 6px 0 0; background: none;
    font-family: var(--font-ui); font-weight: 800; font-variant-numeric: tabular-nums; text-align: right; }
  .num :global(input:hover) { background: var(--field); }
  .num :global(input:focus) { background: var(--card); border-color: var(--ink); box-shadow: 0 1px 0 var(--ink); }
  .bad .num :global(input) { border-color: var(--bad); color: var(--bad); }
  .err { margin: 0 0 4px; font-size: 13px; line-height: 1.35; color: var(--bad); }

  input[type='range'] { width: 100%; height: 30px; margin: 0; border: 0; background: none; box-shadow: none; cursor: pointer; }
  input[type='range']::-webkit-slider-runnable-track { height: 4px; border-radius: 2px;
    background: linear-gradient(var(--ink) 0 0) 0 / var(--p) 100% no-repeat color-mix(in srgb, var(--ink) 24%, transparent); }
  input[type='range']::-moz-range-track { height: 4px; border-radius: 2px; background: color-mix(in srgb, var(--ink) 24%, transparent); }
  input[type='range']::-moz-range-progress { height: 4px; border-radius: 2px; background: var(--ink); }
  input[type='range']::-webkit-slider-thumb { appearance: none; width: 22px; height: 22px; margin-top: -9px; border-radius: 50%; background: var(--ink); }
  input[type='range']::-moz-range-thumb { width: 22px; height: 22px; border: 0; border-radius: 50%; background: var(--ink); }
  input[type='range']:focus-visible::-webkit-slider-thumb { outline: 3px solid var(--ink); outline-offset: 3px; }
  input[type='range']:focus-visible::-moz-range-thumb { outline: 3px solid var(--ink); outline-offset: 3px; }
  input[type='range']:disabled { opacity: 0.45; cursor: not-allowed; }
</style>
