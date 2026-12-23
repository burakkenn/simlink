<script lang="ts">
  import { tip } from '../lib/tip';
  import { symHtml } from '../lib/sym';
  import type { CaseRow } from '../lib/api';
  import { fmt } from '../lib/format';
  import { t, tr } from '../lib/i18n.svelte';
  import { app } from '../lib/store.svelte';
  import { flagText, meshStep } from '../lib/view';

  let { rows }: { rows: CaseRow[] } = $props();

  const paramCols = $derived(rows.length ? Object.keys(rows[0].params) : []);
  const outCols = $derived.by(() => {
    const s = new Set<string>();
    for (const r of rows) for (const [k, v] of Object.entries(r.outputs)) if (!Array.isArray(v)) s.add(k);
    return [...s];
  });
  const tpl = $derived(app.template);
  /** the main result, then the local ones, the other results and the sizes */
  const first = $derived(tpl ? [tpl.main_output, ...(tpl.local_outputs ?? []).map(([k]) => k)] : []);
  const cols = $derived([
    ...[...first.filter((k) => outCols.includes(k)), ...outCols.filter((k) => !first.includes(k))].map((name) => ({ name, out: true })),
    ...paramCols.map((name) => ({ name, out: false })),
  ]);
  const withUnit = (name: string, unit?: string) => (unit && unit !== '-' ? `${name} [${unit}]` : name);
  const param = (k: string) => tpl?.params.find((p) => p.name === k);
  const KIND: Record<string, string> = { tamam: 'ok', 'geçersiz': 'off', hata: 'bad', 'yakınsamadı': 'warn', 'hedefe ulaşılamadı': 'warn' };
</script>

<section aria-label={t('Sonuçlar')}>
  <div class="scroll">
    <table>
      <thead>
        <tr>
          <th>{t('durum')}</th>
          {#each cols as { name: c, out } (`${out} ${c}`)}<th class="num" use:tip={tr(out ? tpl?.outputs?.[c]?.[0] ?? '' : param(c)?.label ?? '')}>{@html symHtml(withUnit(c, out ? tpl?.outputs?.[c]?.[1] : param(c)?.unit))}</th>{/each}
          <th class="num">{t('referans')}</th><th class="num">{t('ref. sapma %')}</th><th class="num">{t('ağ adımı')}</th><th class="num">{t('ağ değişimi %')}</th><th>{t('uyarılar')}</th><th>{t('mesaj')}</th>
        </tr>
      </thead>
      <tbody>
        {#each rows as r, i (i)}
          <tr class:sel={rows.length > 1 && i === app.look.i} aria-current={rows.length > 1 && i === app.look.i ? 'true' : undefined}>
            <td><span class="st {KIND[r.status]}">{tr(r.status)}</span></td>
            {#each cols as { name: c, out } (`${out} ${c}`)}<td class="num mono" class:main={out && c === tpl?.main_output}>{out ? (typeof r.outputs[c] === 'string' ? tr(String(r.outputs[c])) : fmt(r.outputs[c])) : fmt(r.params[c])}</td>{/each}
            <td class="num mono">{fmt(r.reference)}</td>
            <td class="num mono">{fmt(r.ref_error_pct)}</td>
            <td class="num mono">{meshStep(r)}</td>
            <td class="num mono">{fmt(r.mesh_change_pct)}</td>
            <td>{#each r.flags as f}<span class="st warn">{flagText(f)}</span>{/each}</td>
            <td class="msg">{tr(r.message)}</td>
          </tr>
        {/each}
      </tbody>
    </table>
  </div>
  {#if tpl?.reference_label}
    <p class="hint">{@html symHtml(t('Referans: {*ne}. {çıktı} bununla karşılaştırılır; fark %{s} sınırını aşarsa uyarı çıkar.',
      { ne: t(tpl.reference_label), çıktı: tpl.reference_output ?? '', s: tpl.tolerance_pct ?? '' }))} {t('Sütun adının üstünde durunca anlamı görünür.')}</p>
  {/if}
</section>

<style>
  .scroll { overflow-x: auto; padding-bottom: 12px; }
  .hint { margin: 8px 0 0; font-size: 13px; color: var(--muted); }
  table { border-collapse: collapse; width: 100%; font-size: 13px; }
  th { text-align: left; font-size: 11px; font-weight: 600; color: var(--muted); padding: 6px 10px; white-space: nowrap;
    border-bottom: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); }
  td { padding: 6px 10px; border-bottom: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); white-space: nowrap; }
  tr.sel td { font-weight: 700; background: var(--card); }
  td.main { font-size: 15px; font-weight: 700; }
  tr:last-child td { border-bottom: 0; }
  .num { text-align: right; }
  .msg { white-space: normal; min-width: 220px; color: var(--muted); font-size: 12px; }
  .st { display: inline-block; padding: 2px 9px; margin-right: 4px; border-radius: 999px; font-size: 12px; font-weight: 600; }
  .st.ok { color: var(--ok); background: color-mix(in srgb, var(--ok) 14%, transparent); }
  .st.bad { color: var(--bad); background: color-mix(in srgb, var(--bad) 14%, transparent); }
  .st.warn { color: var(--warn); background: color-mix(in srgb, var(--warn) 14%, transparent); }
  .st.off { color: var(--off); background: color-mix(in srgb, var(--off) 14%, transparent); }
</style>
