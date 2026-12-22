<script lang="ts">
  /** The E range as numbers; the handles on the curve move the same range. */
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
  // Null means "Otomatik": the boxes show the server's automatic range.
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

  function commit(handle: Handle) {
    const text = handle === 'lo' ? loText : hiText;
    if (handle === 'lo') loText = null; else hiText = null;
    const v = text === null ? undefined : parseNum(text);
    if (v !== null && v !== undefined) set(handle, v);
  }

  function enter(handle: Handle, e: KeyboardEvent) {
    if (e.key === 'Enter') commit(handle);
  }
</script>

<div class="range" class:off={disabled}>
  <div class="head">
    <span class="label">{t('E hesap aralığı (MPa)')}</span>
    <button type="button" class="word" class:on={isAuto} aria-pressed={isAuto} {disabled} onclick={() => onchange(null)}>{t('Otomatik')}</button>
  </div>

  <div class="boxes">
    <input inputmode="decimal" {disabled} aria-label={t('Başlangıç (MPa)')}
      value={loText ?? String(lo)} oninput={(e) => (loText = e.currentTarget.value)}
      onblur={() => commit('lo')} onkeydown={(e) => enter('lo', e)} />
    <span class="dash">–</span>
    <input inputmode="decimal" {disabled} aria-label={t('Bitiş (MPa)')}
      value={hiText ?? String(hi)} oninput={(e) => (hiText = e.currentTarget.value)}
      onblur={() => commit('hi')} onkeydown={(e) => enter('hi', e)} />
    <span class="unit">MPa</span>
  </div>
  <p class="hint">{t('Eğrideki turuncu tutamakları da sürükleyebilirsin. Klavyede: ← → ±1, Shift ±10')}</p>

  {#if error}<p class="err" role="alert">{tr(error)}</p>{/if}
</div>

<style>
  .range { display: flex; flex-direction: column; gap: 6px; }
  .range.off { opacity: 0.6; }
  .head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
  .label { font-size: 16px; font-weight: 700; }
  .head button { font-size: 16px; }
  .boxes { display: flex; align-items: center; gap: 8px; font-size: 16px; }
  .boxes input { width: 96px; }
  .dash, .unit, .hint { color: var(--muted); }
  .hint { margin: 0; font-size: 13px; }
  .err { margin: 0; font-size: 14px; color: var(--bad); }
</style>
