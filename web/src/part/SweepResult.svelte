<script lang="ts">
  /** Every size of a range side by side; the one that is chosen stands on the stage. */
  import { reportReady, revealRun } from '../lib/api';
  import { report } from '../lib/report.svelte';
  import { short } from '../lib/format';
  import { t, tr } from '../lib/i18n.svelte';
  import { size } from './sizes.svelte';
  import { part } from './store.svelte';
  import { fails, massText, partFailed, saySweep } from './words';

  let what = $state<'s' | 'u'>('s');
  let wide = $state(380);
  const H = 190, L = 46, R = 14, T = 16, B = 30;
  const values = $derived(part.range.steps), sy = $derived(part.material?.sy ?? null), rho = $derived(part.material?.rho ?? null);
  const rows = $derived((part.swept ?? []).map((r, i) => ({
    i, v: values[i], ok: r.status === 'tamam' && !!r.say, s: r.outputs.s_watch, u: r.outputs.u_max, say: r.say, near: part.movingOf(r), why: r.message,
    mass: rho && part.job?.part?.cases?.[i] ? (part.job.part.cases[i].volume * rho) / 1000 : null })));
  const good = $derived(rows.filter((r) => r.ok));
  const at = $derived(rows[part.case]);
  const said = $derived(saySweep(good.map((r) => r.say!.code), rows.length));
  const nice = (m: number) => { const e = 10 ** Math.floor(Math.log10(m || 1)); return [1, 1.5, 2, 3, 4, 5, 6, 8, 10].map((k) => k * e).find((k) => k >= m * 0.9999)!; };
  const top = $derived(nice(1.12 * Math.max(...good.map((r) => r[what] as number), what === 's' && sy ? sy : 0)));
  const x = (v: number) => L + 14 + ((v - values[0]) / (values[values.length - 1] - values[0])) * (wide - L - R - 28), y = (q: number) => H - B - (q / top) * (H - T - B);
  /** as many of the sizes under the chart as there is room for, the chosen one always */
  const every = $derived(Math.max(1, Math.ceil((44 * rows.length) / (wide - L - R))));

  /** as wide as a finger, but never over the next point */
  const hit = $derived(Math.min(40, (wide - L - R - 28) / Math.max(1, rows.length - 1)));

  const file = $derived(report.of(part.job?.folder));
  let can = $state({ pdf: true });
  reportReady().then((r) => { can = r; }).catch(() => {});
  async function reveal() {
    part.error = null;
    try { await revealRun(part.job!.folder!); } catch (e) { part.error = (e as Error).message; }
  }
</script>

<section class="screen" aria-label={t('Ölçülerin sonucu')}>
  <div class="nav"><button class="word" onclick={() => part.go('setup')}>‹ {t('Yüzeyler')}</button></div>
  <h2 tabindex="-1">{part.range.name}</h2>
  {#if part.job?.old}<p class="small">{t('Eski çalışma açık: {tarih}', { tarih: tr(part.job.old) })}</p>{/if}
  {#if good.length}
    <p class="verdict" class:amber={said.amber} class:bad={said.bad} role="status">{said.main}</p>
    {#each said.warn as w (w)}<p class="small">{w}</p>{/each}
    <div class="two" role="group" aria-label={t('Grafik')}>
      <button class="word" class:on={what === 's'} aria-pressed={what === 's'} onclick={() => (what = 's')}>{t('Gerilme')}</button>
      <button class="word" class:on={what === 'u'} aria-pressed={what === 'u'} onclick={() => (what = 'u')}>{t('Yer değiştirme')}</button>
    </div>
    <div bind:clientWidth={wide}>
      <svg width={wide} height={H} role="img" aria-label={what === 's' ? t('Ölçüye göre gerilme') : t('Ölçüye göre yer değiştirme')}>
        {#each [0, 0.5, 1] as q (q)}<line x1={L} x2={wide - R} y1={y(q * top)} y2={y(q * top)} class="grid" /><text x={L - 8} y={y(q * top) + 4} text-anchor="end">{short(q * top)}</text>{/each}
        {#if what === 's' && sy}<line x1={L} x2={wide - R} y1={y(sy)} y2={y(sy)} class="yield" /><text x={wide - R} y={y(sy) - 6} text-anchor="end" class="ytext">{t('Akma {v} MPa', { v: short(sy) })}</text>{/if}
        <polyline points={good.map((r) => `${x(r.v)},${y(r[what] as number)}`).join(' ')} />
        {#each rows as r (r.i)}
          {#if r.ok}<circle cx={x(r.v)} cy={y(r[what] as number)} r={r.i === part.case ? 8 : 5} class:on={r.i === part.case} />{/if}
          {#if r.i === part.case || (r.i % every === 0 && Math.abs(r.i - part.case) >= every)}<text x={x(r.v)} y={H - 9} text-anchor="middle" class:lit={r.i === part.case}>{size(r.v)}</text>{/if}
          {#if r.ok}<rect x={x(r.v) - hit / 2} y="0" width={hit} height={H} fill="transparent" role="presentation" onclick={() => part.showCase(r.i)} />{/if}
        {/each}
      </svg>
    </div>
    <div role="group" aria-label={t('Ölçüler')}>
      <div class="tr head" aria-hidden="true"><span>{t('Ölçü')}</span><span>{what === 's' ? t('Gerilme') : t('Yer değ.')}</span><span>{t('Güvenlik')}</span><span>{t('Kütle')}</span></div>
      {#each rows as r (r.i)}
        <button class="tr" class:on={r.i === part.case} aria-pressed={r.i === part.case} disabled={!r.ok} onclick={() => part.showCase(r.i)}>
          <b>{part.range.text(r.v)}</b>
          {#if r.ok}<span>{(what === 's' ? r.near.stress : r.near.shift) ? '≈ ' : ''}{what === 's' ? `${short(r.s!)} MPa` : `${short(r.u!)} mm`}</span><span class:low={fails(r.say!.code)}>{r.say!.factor == null ? '–' : short(r.say!.factor)}</span>
          {:else}<span>{t('çözülemedi')}</span><span>–</span>{/if}
          <span>{r.mass ? massText(r.mass) : '–'}</span></button>
      {/each}
    </div>
    {#each rows.filter((r) => !r.ok && r.why) as r (r.i)}<p class="small">{part.range.text(r.v)}: {tr(r.why)}</p>{/each}
    <p class="small">{t('Bir satıra ya da noktaya dokun: parça o ölçüye geçer.')}</p>
    {#if at?.ok}<div class="acts"><button class="word" onclick={() => part.go('result')}>{t('{v} sonucunu aç', { v: part.range.text(at.v) })} ›</button><button class="word" onclick={() => part.useCase()}>{t('Bu ölçüyü kullan')}</button></div>{/if}
    {#if part.job?.folder}
      <button class="primary wide" disabled={report.saving || part.busy} onclick={() => report.save(part.job!.folder!, can, 'part')}>{report.saving ? t('Rapor hazırlanıyor…') : t('Raporu kaydet')}</button>
      {#if file.error}<p class="err" role="alert">{tr(file.error)}</p>{/if}
      {#if file.saved}<p class="small" role="status">{tr(file.saved)}</p>{/if}
      <button class="link" onclick={reveal}>{t('Klasörü aç')}</button>
    {/if}
  {/if}
  {#if part.error}<p class="err" role="alert">{tr(part.error)}</p>{:else if partFailed(part.job)}<p class="err" role="alert">{partFailed(part.job)}</p>{/if}
</section>

<style>
  .verdict { font-size: 18px; font-weight: 700; line-height: 1.4; }
  .verdict.amber { color: var(--warn); } .verdict.bad { color: var(--bad); }
  .two, .acts { display: flex; flex-wrap: wrap; gap: 0 24px; }
  .link { align-self: flex-start; }
  svg { display: block; overflow: visible; }
  text { fill: var(--muted); font-size: 13px; font-variant-numeric: tabular-nums; }
  .lit { fill: var(--ink); font-weight: 800; }
  .grid { stroke: var(--grid); } .yield { stroke: var(--bad); stroke-dasharray: 6 5; stroke-width: 1.5; } .ytext { fill: var(--bad); }
  polyline { fill: none; stroke: var(--series-1); stroke-width: 2.5; }
  circle { fill: var(--series-1); stroke: var(--bg); stroke-width: 2; } circle.on { fill: var(--accent); }
  rect { cursor: pointer; }
  .tr { display: grid; grid-template-columns: 1.1fr 1.15fr 0.9fr 0.8fr; gap: 8px; align-items: center; width: 100%; min-height: 44px; padding: 0 6px; border-bottom: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); border-radius: 0; background: none; font-size: 15px; font-variant-numeric: tabular-nums; text-align: right; }
  .tr > :first-child { text-align: left; }
  .head { min-height: 28px; font-size: 13px; color: var(--muted); }
  button.tr.on { background: var(--field); box-shadow: inset 3px 0 var(--accent); }
  .low { color: var(--bad); font-weight: 800; }
</style>
