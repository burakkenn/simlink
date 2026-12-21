<script lang="ts">
  import { clampRange, nudge, type Range, type Handle } from '../lib/range';
  import { parseNum } from '../../lib/parse';
  import { t, tr } from '../../lib/i18n.svelte';

  let { value, auto, max, onchange, disabled = false, error = null }: {
    value: Range | null;
    auto: Range;
    max: number;
    onchange: (r: Range | null) => void;
    disabled?: boolean;
    error?: string | null;
  } = $props();

  const top = $derived(Math.max(1, Math.ceil(max)));
  // Null means "Otomatik": the handles show the server's automatic range.
  const shown = $derived(clampRange(value ?? auto, top));
  const lo = $derived(shown[0]);
  const hi = $derived(shown[1]);
  const isAuto = $derived(value === null);

  // Number boxes keep what the user typed; they commit on blur or Enter, so typing "150"
  // does not get clamped halfway through at "1" or "15".
  let loText = $state<string | null>(null);
  let hiText = $state<string | null>(null);

  function set(handle: Handle, v: number) {
    const [l, h] = shown;
    onchange(nudge([l, h], handle, v - (handle === 'lo' ? l : h), top));
  }

  function slide(handle: Handle, e: Event & { currentTarget: HTMLInputElement }) {
    set(handle, Number(e.currentTarget.value));
    // Keep the native thumb where the clamped range says it should be.
    e.currentTarget.value = String(handle === 'lo' ? lo : hi);
  }

  function key(handle: Handle, e: KeyboardEvent) {
    if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
    e.preventDefault();
    const step = (e.shiftKey ? 10 : 1) * (e.key === 'ArrowRight' ? 1 : -1);
    onchange(nudge(shown, handle, step, top));
  }

  function commit(handle: Handle) {
    const text = handle === 'lo' ? loText : hiText;
    if (handle === 'lo') loText = null; else hiText = null;
    const v = text === null ? undefined : parseNum(text);
    if (v !== null && v !== undefined) set(handle, v);
  }

  function enter(handle: Handle, e: KeyboardEvent) {
    if (e.key === 'Enter') commit(handle);
  }

  const pct = (v: number) => `${(v / top) * 100}%`;
</script>

<div class="range" class:off={disabled}>
  <div class="head">
    <span class="label">{t('E hesap aralığı (MPa)')}</span>
    <button type="button" class:on={isAuto} {disabled} onclick={() => onchange(null)}>{t('Otomatik')}</button>
  </div>

  <div class="slider">
    <div class="track"></div>
    <div class="fill" style:left={pct(lo)} style:right={`calc(100% - ${pct(hi)})`}></div>
    <input type="range" class="lo" class:front={lo > top / 2} min="0" max={top} step="1" {disabled}
      aria-label={t('Aralık başlangıcı (MPa)')} value={lo}
      oninput={(e) => slide('lo', e)} onkeydown={(e) => key('lo', e)} />
    <input type="range" class="hi" min="0" max={top} step="1" {disabled}
      aria-label={t('Aralık sonu (MPa)')} value={hi}
      oninput={(e) => slide('hi', e)} onkeydown={(e) => key('hi', e)} />
  </div>

  <div class="boxes">
    <input class="mono" inputmode="decimal" {disabled} aria-label={t('Başlangıç (MPa)')}
      value={loText ?? String(lo)} oninput={(e) => (loText = e.currentTarget.value)}
      onblur={() => commit('lo')} onkeydown={(e) => enter('lo', e)} />
    <span class="dash">–</span>
    <input class="mono" inputmode="decimal" {disabled} aria-label={t('Bitiş (MPa)')}
      value={hiText ?? String(hi)} oninput={(e) => (hiText = e.currentTarget.value)}
      onblur={() => commit('hi')} onkeydown={(e) => enter('hi', e)} />
    <span class="unit">MPa</span>
    <span class="hint">← → ±1, Shift ±10</span>
  </div>

  {#if error}<p class="err" role="alert">{tr(error)}</p>{/if}
</div>

<style>
  .range { display: flex; flex-direction: column; gap: 10px; }
  .range.off { opacity: 0.6; }
  .head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
  .label { font-weight: 600; }
  .head button.on { background: var(--tint); color: var(--accent-ink); }

  .slider { position: relative; height: 22px; }
  .track, .fill { position: absolute; top: 8px; height: 6px; border-radius: 3px; }
  .track { left: 0; right: 0; background: var(--field); }
  .fill { background: var(--accent); }

  /* Two native ranges stacked: the bars ignore the pointer, only the thumbs take it. */
  .slider input[type='range'] {
    position: absolute; inset: 0; width: 100%; height: 22px; margin: 0; padding: 0;
    background: transparent; border: 0; box-shadow: none; pointer-events: none;
  }
  .slider input.front { z-index: 2; }
  .slider input[type='range']:focus { box-shadow: none; }
  .slider input[type='range']::-webkit-slider-runnable-track { background: transparent; height: 22px; }
  .slider input[type='range']::-moz-range-track { background: transparent; height: 22px; }
  .slider input[type='range']::-webkit-slider-thumb {
    appearance: none; pointer-events: auto; cursor: grab;
    width: 18px; height: 18px; margin-top: 2px; border-radius: 50%;
    background: var(--accent); border: 3px solid var(--card); box-shadow: 0 1px 3px rgb(0 0 0 / 0.3);
  }
  .slider input[type='range']::-moz-range-thumb {
    pointer-events: auto; cursor: grab; box-sizing: border-box;
    width: 18px; height: 18px; border-radius: 50%;
    background: var(--accent); border: 3px solid var(--card); box-shadow: 0 1px 3px rgb(0 0 0 / 0.3);
  }
  .slider input[type='range']:focus-visible::-webkit-slider-thumb { box-shadow: 0 0 0 4px var(--tint); }
  .slider input[type='range']:focus-visible::-moz-range-thumb { box-shadow: 0 0 0 4px var(--tint); }
  .slider input[type='range']:disabled::-webkit-slider-thumb { cursor: default; background: var(--muted); }
  .slider input[type='range']:disabled::-moz-range-thumb { cursor: default; background: var(--muted); }

  .boxes { display: flex; align-items: center; gap: 8px; }
  .boxes input { width: 84px; }
  .dash, .unit, .hint { color: var(--muted); }
  .hint { margin-left: auto; font-size: 12px; }
  .err { margin: 0; font-size: 12px; color: var(--warn); }
</style>
