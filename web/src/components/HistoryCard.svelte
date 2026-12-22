<script lang="ts">
  import { app } from '../lib/store.svelte';
  import { t, tr } from '../lib/i18n.svelte';
  import { TEMPLATE_NAMES } from '../lib/view';

  const shown = $derived(app.job?.folder ?? null);
  const total = $derived(app.runs.length);
</script>

<section class="card pad" aria-label={t('Geçmiş çalışmalar')}>
  <div class="head">
    <h2>{t('Geçmiş çalışmalar')}</h2>
    <span class="small">{t('Belgeler\\SimLink\\runs · {n} çalışma', { n: total })}</span>
  </div>
  <p class="small">{t('Aç: sonuçlar, grafikler, görüntüler ve rapor o çalışmadan gelir; ölçü kutuları da onun değerleriyle dolar (malzeme değişmez). Karşılaştır: o çalışmanın eğrisini şu anki grafiğe gri noktalı çizgi olarak ekler.')}</p>
  {#if total}
    <div class="scroll">
      <table>
        <thead><tr><th>{t('tarih')}</th><th>{t('şablon')}</th><th>{t('durumlar')}</th><th>{t('sonuç')}</th><th>{t('not')}</th><th></th></tr></thead>
        <tbody>
          {#each app.runs as r (r.folder)}
            {@const cur = r.folder === shown}
            <tr class:cur>
              <td class="mono">{tr(r.label)}</td>
              <td>{t(TEMPLATE_NAMES[r.template] ?? r.template)}</td>
              <td>{r.n === 1 && r.n_ok === 1 ? t('{n} durum · tamam', { n: 1 }) : t('{n} durum · {k} tamam', { n: r.n, k: r.n_ok })}</td>
              <td class="mono">{r.summary}</td>
              <td class="muted">{r.note.split(' · ').map(tr).join(' · ')}</td>
              <td class="acts">
                {#if cur}<span class="open">{t('şu an açık')}</span>
                  {#if app.view !== 'result' && app.job?.rows.length}<button onclick={() => app.showResult()}>{t('Sonucu göster')}</button>{/if}
                {:else}
                  <button disabled={app.busy} onclick={() => app.openRun(r)}>{t('Aç')}</button>
                  {#if r.template === app.templateKey}
                    <button class="soft" class:on={app.overlay?.folder === r.folder} onclick={() => app.compareRun(r)}>{t('Karşılaştır')}</button>
                  {/if}
                {/if}
              </td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  {:else}
    <p class="small">{t('Henüz kayıtlı çalışma yok. Bir çözüm bitince burada görünür.')}</p>
  {/if}
</section>

<style>
  .pad { padding: 16px 18px; display: flex; flex-direction: column; gap: 10px; }
  .head { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
  h2 { margin: 0; font-size: 15px; }
  .small { margin: 0; font-size: 12px; color: var(--muted); }
  .scroll { max-height: 360px; overflow: auto; }
  table { border-collapse: collapse; width: 100%; font-size: 13px; }
  th { text-align: left; font-size: 11px; font-weight: 600; color: var(--muted); padding: 6px 10px; border-bottom: 1px solid var(--line);
    position: sticky; top: 0; background: var(--card); }
  td { padding: 7px 10px; border-bottom: 1px solid var(--line); }
  tr.cur { background: var(--tint); }
  .muted { color: var(--muted); }
  .acts { white-space: nowrap; text-align: right; }
  .acts button { padding: 4px 12px; font-size: 12px; }
  .soft { background: var(--tint); color: var(--accent-ink); }
  .soft.on { background: var(--accent-fill); color: var(--accent-fill-ink); }
  .open { font-size: 12px; color: var(--accent-ink); font-weight: 600; }
</style>
