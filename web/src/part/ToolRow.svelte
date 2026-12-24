<script lang="ts">
  /** The four tools over a solved part. One that cannot be used stays, faded, and says why. */
  import { t } from '../lib/i18n.svelte';
  import { part } from './store.svelte';
  import { TOOLS, WHY } from './tools';
</script>

<nav class="tools" aria-label={t('Bu parçayla yapabileceklerin')}>
  <div>
    {#each TOOLS as q (q.id)}
      {@const why = part.whyNot(q.id)}
      {@const on = part.screen === q.id || (part.screen === 'tool' && part.extra === q.id)}
      <button class:on class:no={!!why} aria-label={t(q.name)} aria-describedby={`tool-${q.id}`} aria-current={on ? 'page' : undefined} onclick={() => part.openTool(q.id)}>
        <b>{t(q.name)}</b><span id={`tool-${q.id}`}>{why ? t(WHY[why].short, { n: part.loads.length }) : part.working === q.id ? t('ANSYS çalışıyor…') : t(q.ask)}</span>
      </button>
    {/each}
  </div>
</nav>

<style>
  .tools { position: fixed; z-index: 2; top: calc(var(--bar) + 8px); left: calc(var(--edge) - 12px); right: var(--panel); container-type: inline-size; pointer-events: none; }
  div { display: flex; gap: 0 6px; }
  button { display: grid; justify-items: start; align-content: start; gap: 3px; min-height: 60px; padding: 6px 12px; border-radius: 10px; background: none; text-align: left; white-space: nowrap; pointer-events: auto; }
  button:hover:not(:disabled) { background: none; }
  b { position: relative; padding-bottom: 4px; font-size: 23px; font-weight: 800; line-height: 1.15; letter-spacing: -0.025em; }
  b::after { content: ''; position: absolute; inset: auto 0 0; height: 3px; border-radius: 2px; background: var(--accent); transform: scaleX(0); transform-origin: 0 50%; transition: transform 180ms var(--ease-out); }
  .on b::after { transform: none; }
  @media (hover: hover) { button:not(.on):hover b::after { transform: none; background: var(--muted); } }
  span { font-size: 13px; color: var(--muted); }
  .no b { color: var(--off); }
  .no span { color: var(--warn); font-weight: 600; }
  /* too narrow for the lines below the names: they are on the page of the tool, and still read out */
  @container (max-width: 860px) {
    b { font-size: 19px; }
    button { padding: 6px 8px; }
    span { white-space: normal; max-width: 13em; line-height: 1.25; }
  }
  @media (max-width: 999px) {
    .tools { left: 4px; right: 4px; top: calc(var(--bar) + 2px); }
    div { gap: 0; justify-content: space-between; }
    button { min-height: 44px; padding: 4px 5px; align-content: center; white-space: normal; }
    b { font-size: 14px; }
    span { display: none; }
  }
  @media (prefers-reduced-motion: reduce) { b::after { transition: none; } }
</style>
