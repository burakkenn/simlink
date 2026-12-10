<script lang="ts">
  import { app } from '../lib/store.svelte';
  import { TEMPLATE_NAMES } from '../lib/view';

  const shown = $derived(app.job?.folder ?? null);
  const total = $derived(app.runs.length);
  const RUNS_DIR = String.raw`Belgeler\SimLink\runs`;
</script>

<section class="card pad" aria-label="Geçmiş çalışmalar">
  <div class="head">
    <h2>Geçmiş çalışmalar</h2>
    <span class="small">{RUNS_DIR} · {total} çalışma</span>
  </div>
  <p class="small">Aç: sonuçlar, grafikler, resimler ve rapor o çalışmadan gelir; ölçü kutuları da onun değerleriyle dolar
    (malzeme değişmez). Karşılaştır: o çalışmanın eğrisini şu anki grafiğe gri noktalı çizgi olarak ekler.</p>
  {#if total}
    <div class="scroll">
      <table>
        <thead><tr><th>tarih</th><th>şablon</th><th>durumlar</th><th>sonuç</th><th>not</th><th></th></tr></thead>
        <tbody>
          {#each app.runs as r (r.folder)}
            {@const cur = r.folder === shown}
            <tr class:cur>
              <td class="mono">{r.label}</td>
              <td>{TEMPLATE_NAMES[r.template] ?? r.template}</td>
              <td>{r.n} durum · {r.n_ok === r.n ? (r.n > 1 ? `${r.n_ok} tamam` : 'tamam') : `${r.n_ok} tamam`}</td>
              <td class="mono">{r.summary}</td>
              <td class="muted">{r.note}</td>
              <td class="acts">
                {#if cur}<span class="open">şu an açık</span>
                {:else}
                  <button disabled={app.busy} onclick={() => app.openRun(r)}>Aç</button>
                  {#if r.template === app.templateKey}
                    <button class="soft" class:on={app.overlay?.folder === r.folder} onclick={() => app.compareRun(r)}>Karşılaştır</button>
                  {/if}
                {/if}
              </td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  {:else}
    <p class="small">Henüz kayıtlı çalışma yok. Bir çözüm bitince burada görünür.</p>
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
  .soft.on { background: var(--accent); color: #fff; }
  .open { font-size: 12px; color: var(--accent-ink); font-weight: 600; }
</style>
