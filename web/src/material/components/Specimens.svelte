<script lang="ts">
  import { tip } from '../../lib/tip';
  import Icon from './Icon.svelte';
  import { t, tr } from '../../lib/i18n.svelte';
  import { material as app, AVERAGE } from '../lib/store.svelte';
  import { gpa, mpa } from '../lib/format';

  let open = $state(false);
  const onlyOne = $derived(app.specimens.filter((s) => s.included).length === 1);

  function summary(i: number): string {
    const m = app.members[i];
    if (!m) return '…';
    return m.error ? tr(m.error) : `E ${gpa(m.E)} GPa · UTS ${mpa(m.uts)} MPa`;
  }
</script>

<div class="box">
  <button class="btn" aria-expanded={open} onclick={() => (open = !open)}>
    <Icon name="layers" size={16} /> {t('Numuneler ({n})', { n: app.specimens.length })}
  </button>

  {#if open}
    <ul>
      <li class:on={app.isAverage}>
        <button class="pick" aria-pressed={app.isAverage} onclick={() => app.show(AVERAGE)}><b>{t('Ortalama')}</b></button>
      </li>
      {#each app.specimens as s, i (s.info.file_id)}
        <li class:on={app.view === i}>
          <input type="checkbox" checked={s.included} disabled={s.included && onlyOne}
            use:tip={t('Ortalamaya dahil')} aria-label={t('{ad} ortalamaya dahil', { ad: s.info.name })} onchange={() => app.toggle(i)} />
          <button class="pick" aria-pressed={app.view === i} use:tip={s.info.name} onclick={() => app.show(i)}>
            <b>{s.info.name}</b>
            <small class:bad={!!app.members[i]?.error}>{summary(i)}</small>
          </button>
          {#if app.members[i]?.warn}<span class="warn" use:tip={t('Bu numunede uyarı var')}><Icon name="warn" size={15} /></span>{/if}
        </li>
      {/each}
    </ul>
  {:else if !app.isAverage}
    <button class="btn" onclick={() => app.show(AVERAGE)}><Icon name="undo" size={16} /> {t('Ortalamaya dön')}</button>
  {/if}
</div>

<style>
  .box { padding: 12px; display: flex; flex-direction: column; gap: 8px; }
  .btn { display: flex; align-items: center; justify-content: center; gap: 8px; width: 100%; }
  ul { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 2px; max-height: 340px; overflow-y: auto; }
  li { display: flex; align-items: center; gap: 6px; padding: 0 8px; border-radius: 9px; }
  li.on { background: var(--tint); }
  input { flex: none; margin: 0; accent-color: var(--accent); }
  .pick { flex: 1; min-width: 0; padding: 6px 0; background: transparent; text-align: left; display: flex; flex-direction: column; align-items: flex-start; }
  .pick b, .pick small { max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 13px; font-weight: 600; }
  .pick small { font-size: 12px; font-weight: 400; color: var(--muted); }
  li.on .pick b { color: var(--accent-ink); }
  .pick small.bad, .warn { color: var(--warn); }
  .warn { flex: none; display: inline-flex; }
</style>
