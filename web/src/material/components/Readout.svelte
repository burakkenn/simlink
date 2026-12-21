<script lang="ts">
  import { symHtml } from '../../lib/sym';
  let { x, y, show, sym = 'ε' }: { sym?: string; x: string; y: string; show: boolean } = $props();
</script>

<div class="readout" class:on={show} aria-live="off">
  <span><i>{@html symHtml(sym)}</i><b>{x}</b></span>
  <span><i>σ</i><b>{y}</b></span>
</div>

<style>
  .readout {
    position: absolute; left: 78px; top: 46px; z-index: 5; display: none; gap: 14px;
    font: 500 12px var(--font-mono); font-variant-numeric: tabular-nums; color: var(--ink);
    background: var(--card); border: 1px solid var(--line); border-radius: 8px; padding: 6px 10px;
    pointer-events: none;
  }
  .readout.on { display: flex; }
  i { font-style: normal; color: var(--muted); margin-right: 4px; }
  b { font-weight: 500; }
</style>
