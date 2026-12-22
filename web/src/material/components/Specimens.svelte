<script lang="ts">
  import { tip } from '../../lib/tip';
  import Icon from './Icon.svelte';
  import { t, tr } from '../../lib/i18n.svelte';
  import { material as app, AVERAGE } from '../lib/store.svelte';
  import { gpa, mpa } from '../lib/format';

  let { onadd }: { onadd: () => void } = $props();

  const onlyOne = $derived(app.specimens.filter((s) => s.included).length === 1);

  function summary(i: number): string {
    const m = app.members[i];
    if (!m) return '…';
    return m.error ? tr(m.error) : `E ${gpa(m.E)} GPa · UTS ${mpa(m.uts)} MPa`;
  }
</script>

<div class="box">
  {#if app.multi}
    <ul>
      <li>
        <button class="pick" class:on={app.isAverage} aria-pressed={app.isAverage} onclick={() => app.show(AVERAGE)}><b>{t('Ortalama')}</b></button>
      </li>
      {#each app.specimens as s, i (s.info.file_id)}
        <li>
          <input type="checkbox" checked={s.included} disabled={s.included && onlyOne}
            use:tip={t('Ortalamaya dahil')} aria-label={t('{ad} ortalamaya dahil', { ad: s.info.name })} onchange={() => app.toggle(i)} />
          <button class="pick" class:on={app.view === i} aria-pressed={app.view === i} use:tip={s.info.name} onclick={() => app.show(i)}>
            <b class="name">{s.info.name}</b>
            <small class:bad={!!app.members[i]?.error}>{summary(i)}</small>
          </button>
          {#if app.members[i]?.warn}<span class="warn" use:tip={t('Bu numunede uyarı var')}><Icon name="warn" size={18} /></span>{/if}
        </li>
      {/each}
    </ul>
  {:else if app.file}
    <ul><li><span class="pick on"><b class="name">{app.file.name}</b>
      {#if app.result}<small>E {gpa(app.result.results.E)} GPa · UTS {mpa(app.result.results.uts)} MPa</small>{/if}</span></li></ul>
  {/if}
  {#if app.file && !app.file.is_sample}
    <button class="add" onclick={onadd} use:tip={t('Aynı malzemenin başka deneylerini ekle')}><Icon name="plus" size={18} /> {t('Numune ekle')}</button>
  {/if}
</div>

<style>
  .box { display: flex; flex-direction: column; gap: 14px; }
  ul { list-style: none; margin: 0; padding: 0; }
  li { display: flex; align-items: center; gap: 12px; min-height: 58px; padding: 0 2px; border-top: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); }
  li:last-child { border-bottom: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); }
  input { flex: none; width: 20px; height: 20px; margin: 0; accent-color: var(--ink); }
  input:focus-visible { outline: 3px solid var(--ink); outline-offset: 3px; box-shadow: none; }
  .pick { flex: 1; min-width: 0; min-height: 44px; padding: 4px 0; border-radius: 4px; background: none; text-align: left; display: flex; flex-direction: column; justify-content: center; align-items: flex-start; }
  button.pick:hover:not(:disabled) { background: none; }
  button.pick:hover b { text-decoration: underline; text-underline-offset: 4px; }
  .pick b, .pick small { max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .pick b { padding-bottom: 2px; font-size: 16px; font-weight: 600; }
  .pick small { font-size: 14px; color: var(--muted); }
  /* the one on screen, as a chosen word */
  .pick.on b { font-weight: 800; box-shadow: inset 0 -3px 0 var(--accent); }
  .pick small.bad { color: var(--bad); }
  .warn { flex: none; display: inline-flex; color: var(--warn); }
  .add { display: flex; align-items: center; justify-content: center; gap: 8px; min-height: 46px; border: 1.5px solid var(--ink); border-radius: 12px; background: none; font-size: 16px; font-weight: 700; }
</style>
