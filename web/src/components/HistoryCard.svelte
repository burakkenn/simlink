<script lang="ts">
  /** "Geçmiş": the drawer over the right side of any screen. It is no dialog: the keyboard may leave it, and then it closes,
   *  because what comes next can lie under it. */
  import { onMount, tick } from 'svelte';
  import Silhouette from './Silhouette.svelte';
  import type { RunInfo } from '../lib/api';
  import { app } from '../lib/store.svelte';
  import { t, tr } from '../lib/i18n.svelte';
  import { part } from '../part/store.svelte';
  import { runDate, runExtra, runName, runResult } from '../lib/runs';

  /** closes and gives the focus back to the bar */
  let { onclose }: { onclose: () => void } = $props();

  const own = $derived(part.bay === 'own');
  /** a part's run whose choices were changed since is not what is open: it can be opened again */
  const shown = $derived((own ? part.resultScreen && part.job?.folder : app.job?.folder) || null);
  const result = $derived(own ? part.screen === 'result' : app.view === 'result');
  const busy = $derived(app.busy || part.busy);
  /** the buttons of the newest run that can be opened are in sight, so it is known that there are some */
  const hint = $derived(app.runs.find((r) => r.folder !== shown)?.folder);

  let heading: HTMLHeadingElement;
  onMount(() => heading.focus({ preventScroll: true }));

  /** Aç and Sonucu göster close the drawer; the keyboard goes on from the heading of what they show. */
  async function go(run: RunInfo | null) {
    if (run?.template === 'part') {
      app.historyError = await part.openRun(run.folder);
      if (app.historyError) return;
      app.closeHistory();
    } else if (run) {
      if (!await app.openRun(run)) return;
      part.setBay('ready');
    } else if (own) {
      part.go(part.resultScreen ?? 'setup');
      app.closeHistory();
    } else app.showResult();
    await tick();
    document.querySelector<HTMLElement>('.sim :is(.sum, .sizes) h2, .own .panel h2')?.focus();
  }
  function onfocusin(e: FocusEvent) {
    if (e.target instanceof Element && !e.target.closest('.history, header.bar')) app.closeHistory();
  }
</script>

<svelte:window {onfocusin} />

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions (Escape does the same) -->
<div class="away" onclick={onclose}></div>
<section class="history" aria-label={t('Geçmiş çalışmalar')}>
  <div class="head">
    <h2 bind:this={heading} tabindex="-1">{t('Geçmiş')}</h2>
    <p>{t('Açmak malzemeyi değiştirmez. Karşılaştırmak grafiğe gri noktalı bir çizgi ekler.')}</p>
    {#if app.listed}<p class="where">{t('Belgeler\\SimLink\\runs · {n} çalışma', { n: app.runs.length })}</p>{/if}
    {#if app.historyError}<p class="err" role="alert">{tr(app.historyError)}</p>{/if}
  </div>
  {#if app.runs.length}
    <ul>
      {#each app.runs as r (r.folder)}
        {@const cur = r.folder === shown}
        {@const on = app.overlay?.folder === r.folder}
        {@const extra = runExtra(r)}
        {@const who = `${runName(r)}, ${runDate(r)}`}
        <li class:keep={cur || on} class:hint={r.folder === hint}>
          <span class="shape"><Silhouette key={r.template} /></span>
          <div class="what">
            <b>{runName(r)}</b>
            <span>{[runDate(r), runResult(r)].filter(Boolean).join(', ')}</span>
            {#if extra}<span class="extra">{extra}</span>{/if}
          </div>
          {#if cur}<span class="open">{t('şu an açık')}</span>{/if}
          <div class="acts">
            {#if !cur}
              <button aria-label={`${t('Aç')}: ${who}`} disabled={busy} onclick={() => go(r)}>{t('Aç')}</button>
              {#if !own && r.template === app.templateKey}
                <button aria-label={`${t('Karşılaştır')}: ${who}`} class:on aria-pressed={on} onclick={() => app.compareRun(r)}>{t('Karşılaştır')}</button>
              {/if}
            {:else if !result && (own || app.job?.rows.length)}
              <button aria-label={`${t('Sonucu göster')}: ${who}`} onclick={() => go(null)}>{t('Sonucu göster')}</button>
            {/if}
          </div>
        </li>
      {/each}
    </ul>
  {:else if app.listed}
    <p class="none">{t('Henüz kayıtlı çalışma yok. Bir çözüm bitince burada görünür.')}</p>
  {:else if !app.historyError}
    <p class="none" role="status">{t('Yükleniyor…')}</p>
  {/if}
</section>

<style>
  .away { position: fixed; inset: 0; z-index: 6; }
  .history { position: fixed; inset: 0 0 0 auto; z-index: 7; width: var(--drawer); display: flex; flex-direction: column;
    padding: calc(var(--bar) + 12px) 0 0 36px; background: var(--bg); box-shadow: var(--shadow-drawer);
    animation: drawer-in 260ms var(--ease-out); transition: background-color 150ms; }
  .head { padding: 0 var(--edge) 14px 0; }
  h2 { width: fit-content; margin: 0 0 6px; border-radius: 6px; font-size: 34px; font-weight: 800; letter-spacing: -0.035em; line-height: 1.1; }
  p { margin: 0; font-size: 14px; color: var(--muted); }
  .where { font-size: 12px; }
  .err { margin-top: 8px; color: var(--bad); font-weight: 600; }
  .none { padding-right: var(--edge); font-size: 16px; }

  /* room on the sides, so the focus ring is not cut */
  ul { flex: 1; min-height: 0; margin: 0 0 0 -8px; padding: 0 var(--edge) 20px 8px; overflow-y: auto; list-style: none; }
  li { display: flex; align-items: center; gap: 14px; min-height: 86px; padding: 10px 0; border-top: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); }
  li:last-child { border-bottom: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); }
  .shape { flex: none; width: 24px; height: 63px; color: var(--muted); }
  .what { flex: 1; min-width: 0; display: flex; flex-direction: column; }
  b { font-size: 18px; font-weight: 700; line-height: 1.35; }
  .what span { font-size: 15px; color: var(--muted); }
  .what .extra { font-size: 13px; }
  .open { flex: none; font-size: 14px; font-weight: 700; }
  .acts { flex: none; display: flex; gap: 10px; }
  .acts:not(:has(> *)) { display: none; }
  button { min-height: 44px; padding: 8px 15px; border: 1.5px solid var(--ink); border-radius: 11px; background: none; font-size: 15px; font-weight: 700; }
  button.on, button.on:hover:not(:disabled) { background: var(--ink); color: var(--bg); }

  /* seen on the row in use, but always there for the keyboard and for screen readers */
  @media (hover: hover) {
    .acts { opacity: 0; transition: opacity 120ms; }
    li:is(:hover, :focus-within, .keep) .acts, ul:not(:has(li:is(:hover, :focus-within))) .hint .acts { opacity: 1; }
  }
</style>
