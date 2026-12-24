<script lang="ts">
  /** Every mesh that was solved, and one more where that can help. */
  import Icon from '../components/Icon.svelte';
  import { fmt, pct, short } from '../lib/format';
  import { t, tr } from '../lib/i18n.svelte';
  import { timeRange } from '../lib/view';
  import { part } from './store.svelte';
  import { partFailed, partJobText } from './words';

  const row = $derived(part.row);
  const mesh = $derived(row?.mesh ?? []);
  const last = $derived(row?.mesh_level ?? mesh.length - 1);
  const change = (i: number, of: (m: (typeof mesh)[number]) => number | null | undefined): string => {
    const a = i > 0 ? of(mesh[i - 1]) : null, b = of(mesh[i]);
    return a && b != null ? t('%{v}', { v: pct(((b - a) / a) * 100) }) : '–';
  };
</script>

<section class="screen" aria-label={t('Ağ')}>
  <div class="nav"><button class="word" onclick={() => part.go('result')}>‹ {t('Sonuca dön')}</button></div>
  <h2 tabindex="-1">{t('Ağ')}</h2>
  {#if row}
    <p class="lead">{row.say?.settled && part.moving.shift ? t('Gerilme oturdu, ama yer değiştirme son iki ağ arasında %2’den çok değişti: yer değiştirme yaklaşık.') : row.say?.settled ? t('Son iki ağ arasında gerilme en çok %2 değişti: sonuç ağa bağlı değil.') : row.say?.code === 'sharp' ? t('Gerilme ağ sıklaştıkça artıyor. Keskin bir köşede bu hep böyle olur; köşeyi yuvarlatıp yeniden dene.')
      : mesh.length > 1 ? t('Son iki ağ arasında gerilme %2’den çok değişti: sonuç yaklaşık.') : t('Tek ağ çözülebildi: sonucun ağa bağlı olup olmadığı bilinmiyor.')}</p>
    <div class="scroll"><table>
      <thead><tr><th>{t('ağ')}</th><th>{t('eleman')}</th><th>{t('gerilme (MPa)')}</th><th>{t('değişim')}</th><th>{t('yer değ. (mm)')}</th></tr></thead>
      <tbody>
        {#each mesh as m, i (m.level)}
          <tr class:sel={m.level === last}><td>{t('{n}. ağ', { n: m.level + 1 })}{m.level === last ? ' ✓' : ''}</td><td>{m.n_elem ?? '–'}</td>
            <td>{m.failed || m.value == null ? '–' : short(m.value)}</td><td>{m.failed ? '–' : change(i, (q) => q.value)}</td><td>{m.failed || m.local?.u_max == null ? '–' : short(m.local.u_max)}</td></tr>
        {/each}
      </tbody>
    </table></div>
    <p class="small">{t('Her adımda eleman boyu, en yüksek gerilmenin çevresinde yarıya, parçanın geri kalanında 1,25’e bölünür. Son ağ: {n} düğüm.', { n: fmt(row.outputs.nodes) })}</p>
    {#if row.refine_failed}<p class="err" role="alert">{t('Daha sık ağ çözülemedi; sonuçlar önceki ağdan.')}</p>{/if}
    {#if part.busy}
      <button class="stop" disabled={part.job?.stopping} onclick={() => part.stop()}><Icon name="stop" size={16} /> {t('Durdur')}</button>
      <p class="small" role="status">{partJobText(part.job)}</p>
    {:else if row.can_refine}
      <button class="primary wide" onclick={() => part.refine()}>{t('Ağı bir adım daha sıklaştır')}</button>
      {#if part.swept}<p class="small">{t('Aralıkta ağı yetersiz kalan bütün ölçüler sıklaştırılır.')}</p>{/if}
      {#if row.next_seconds != null}<p class="small">{t('tahmini {süre}', { süre: timeRange(row.next_seconds) })}</p>{/if}
    {/if}
  {/if}
  {#if part.error}<p class="err" role="alert">{tr(part.error)}</p>{:else if partFailed(part.job)}<p class="err" role="alert">{partFailed(part.job)}</p>{/if}
</section>

<style>
  .lead { font-size: 18px; font-weight: 700; line-height: 1.4; }
  .scroll { overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; font-size: 14px; font-variant-numeric: tabular-nums; }
  th { font-size: 12px; font-weight: 600; color: var(--muted); }
  th, td { padding: 8px 6px; text-align: right; border-bottom: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); }
  :is(th, td):first-child { padding-left: 0; text-align: left; white-space: nowrap; }
  .sel td { font-weight: 700; }
  .stop { display: inline-flex; align-items: center; justify-content: center; gap: 6px; min-height: 50px; border-radius: 12px; font-size: 16px; font-weight: 700; }
</style>
