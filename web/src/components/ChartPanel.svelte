<script lang="ts">
  import { symHtml, symInHtml } from '../lib/sym';
  import { onMount } from 'svelte';
  import Plotly from 'plotly.js-basic-dist-min';
  import type { CaseRow } from '../lib/api';
  import { app } from '../lib/store.svelte';
  import { rich, t, tr } from '../lib/i18n.svelte';
  import { chartColors, baseLayout, axis, MONO } from '../charts/theme';
  import { caseBits, caseLabel, heywood, isTensile, partial, solved, sweptKeys, testRow } from '../lib/view';
  import { fmt } from '../lib/format';

  let { rows }: { rows: CaseRow[] } = $props();
  let plot: HTMLDivElement;
  let plot2: HTMLDivElement | undefined = $state();
  let themeTick = $state(0);
  const CONFIG = { displayModeBar: false, responsive: true, displaylogo: false };

  const ok = $derived(solved(rows));
  const plate = $derived(app.templateKey === 'plate');
  const notched = $derived(app.templateKey === 'notched');
  const cmpHit = $derived(isTensile(app.templateKey) ? testRow(rows, 'max_diff_pct') : null);
  const peakHit = $derived(notched ? testRow(rows, 'peak_diff_pct') : null);
  const cmp = $derived(cmpHit?.row.outputs ?? null);
  const peak = $derived(peakHit?.row.outputs ?? null);
  const swept = $derived(plate ? [] : sweptKeys(rows));
  const ov = $derived(app.overlay?.template === app.templateKey && app.overlay.curves.length ? app.overlay : null);
  /** a sweep compared no case to the tests: their size was not in the range */
  const noTestSize = $derived(swept.length > 0 && !cmp && !peak && (notched ? (app.job?.test_curves ?? []).length > 0 : !!app.job?.test_curve));
  const PALETTE = ['#11a08a', '#2f6fd0', '#8e5bd0', '#d08a2f', '#c0392b', '#5a6b7d'];
  const labelOf = (k: string) => {
    const label = app.template?.params.find((p) => p.name === k)?.label;
    return label ? tr(label) : k;
  };
  const unitOf = (k: string) => {
    const u = app.template?.params.find((p) => p.name === k)?.unit;
    return u && u !== '-' ? ` [${u}]` : '';
  };
  const plain = (r: CaseRow) => (rows.length > 1 ? `ANSYS ${caseBits(rows, rows.indexOf(r)) || caseLabel(rows, rows.indexOf(r))}` : 'ANSYS (SimLink)');
  const name = (r: CaseRow) => (partial(r) ? t('{*ad} — yarım eğri', { ad: plain(r) }) : plain(r));
  const cut = $derived([cmpHit, peakHit].some((h) => h && partial(h.row)));
  const color = (i: number, c: { s1: string }) => (rows.length > 1 ? PALETTE[i % PALETTE.length] : c.s1);

  onMount(() => {
    const mo = new MutationObserver(() => themeTick++);
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    return () => { mo.disconnect(); Plotly.purge(plot); };
  });

  $effect(() => {
    void themeTick;
    const c = chartColors();
    const ref = { color: c.muted, dash: 'dash', width: 1.6 };
    let data: any[] = [];
    let xt = '', yt = '';
    if (plate) {
      const pts = ok.map((r) => [r.params.d / r.params.W, r.outputs.kt_net] as [number, number]).sort((a, b) => a[0] - b[0]);
      const dw = Array.from({ length: 100 }, (_, i) => 0.02 + (0.88 * i) / 99);
      data = [
        { x: dw, y: dw.map(heywood), mode: 'lines', name: t('Heywood (el hesabı)'), line: ref, hoverinfo: 'skip' },
        { x: pts.map((p) => p[0]), y: pts.map((p) => p[1]), mode: 'markers+lines', name: 'ANSYS (SimLink)',
          line: { color: c.s1, width: 2.2 }, marker: { size: 8, color: c.s1, line: { width: 2, color: c.card } },
          hovertemplate: 'd/W %{x:.3f}<br>Kt %{y:.3f}<extra></extra>' },
      ];
      xt = 'd/W'; yt = 'Kt_net';
      if (!ok.length) data = data.slice(0, 1);
    } else if (notched && ok[0]) {
      const tests = app.job?.test_curves ?? [];
      const colors = [c.s2, c.s3];
      tests.forEach((test, i) => data.push({ x: test.points.map((p) => p[0]), y: test.points.map((p) => p[1] / 1000), mode: 'lines',
        name: test.name.replace(/\.[^.]+$/, ''), line: { color: colors[i] ?? c.muted, dash: 'dash', width: 1.8 },
        hovertemplate: 'ΔL %{x:.3f} mm<br>F %{y:.2f} kN<extra></extra>' }));
      ok.forEach((r, i) => {
        const e = r.outputs.curve as [number, number][];
        data.push({ x: e.map((p) => p[0]), y: e.map((p) => p[1] / 1000), mode: 'lines', name: name(r),
          line: { color: color(i, c), width: rows.length > 1 ? 2.4 : 3 }, hovertemplate: 'ΔL %{x:.3f} mm<br>F %{y:.2f} kN<extra></extra>' });
      });
      xt = t('Uzama (ölçüm boyu) [mm]'); yt = t('Kuvvet [kN]');
    } else if (ok[0]) {
      const tc = app.job?.test_curve;
      (app.job?.specimen_curves ?? []).forEach((sp) => data.push({ x: sp.points.map((p) => p[0]), y: sp.points.map((p) => p[1]), mode: 'lines',
        name: sp.name.replace(/\.[^.]+$/, ''), line: { color: c.muted, dash: 'dash', width: 1.2 }, hoverinfo: 'skip' }));
      if (tc) data.push({ x: tc.map((p) => p[0]), y: tc.map((p) => p[1]), mode: 'lines', name: t('Test'), line: ref, hoverinfo: 'skip' });
      ok.forEach((r, i) => {
        const e = r.outputs.eng_curve as [number, number][];
        data.push({ x: e.map((p) => p[0]), y: e.map((p) => p[1]), mode: 'lines', name: name(r),
          line: { color: color(i, c), width: 2.2 }, hovertemplate: 'ε %{x:.4f}<br>σ %{y:.1f} MPa<extra></extra>' });
      });
      xt = t('Mühendislik gerinimi [-]'); yt = t('Mühendislik gerilmesi [MPa]');
    }
    const fr = app.job?.template === app.templateKey ? app.job?.fracture : null;
    if (fr && ok[0]) {
      const kn = notched ? 1000 : 1;
      const unit = notched ? 'ΔL %{x:.3f} mm<br>F %{y:.2f} kN' : 'ε %{x:.4f}<br>σ %{y:.1f} MPa';
      if (fr.tests.length) data.push({ x: fr.tests.map((p) => p[0]), y: fr.tests.map((p) => p[1] / kn), mode: 'markers',
        name: t('testte tahmini kopma'), marker: { size: 12, color: c.card, line: { width: 2.5, color: c.ink } }, hovertemplate: `${unit}<extra>${t('testte tahmini kopma')}</extra>` });
      const hits = fr.mode === 'manual' ? ok.filter((r) => r.outputs.crack_dl != null) : [];
      // the solve stops where the crack starts: its curve's last point
      const ends = hits.map((r) => (notched ? r.outputs.curve : r.outputs.eng_curve).at(-1) as [number, number]);
      if (ends.length) data.push({ x: ends.map((p) => p[0]), y: ends.map((p) => p[1] / kn), mode: 'markers',
        name: t('ANSYS çatlak başlangıcı'), marker: { size: 14, symbol: 'x', color: '#c0392b' }, hovertemplate: `${unit}<extra>${t('çatlak başlangıcı')}</extra>` });
    }
    if (ov) {
      // Karşılaştır: another run of this template, grey and dotted under the current curves
      const kn = notched ? 1000 : 1;
      const grey = ov.curves.map((curve, i) => ({ x: curve.points.map((p) => p[0]), y: curve.points.map((p) => p[1] / kn),
        mode: plate ? 'markers+lines' : 'lines', name: `${t('karşılaştırılan: {ad}', { ad: tr(ov.label) })}${ov.curves.length > 1 ? ` · ${curve.name}` : ''}`,
        line: { color: c.muted, dash: 'dot', width: 2.2 }, marker: { size: 6, color: c.muted }, opacity: i ? 0.75 : 1, hoverinfo: 'skip' }));
      data = [...grey, ...data];
      if (!xt) [xt, yt] = plate ? ['d/W', 'Kt_net'] : notched ? [t('Uzama (ölçüm boyu) [mm]'), t('Kuvvet [kN]')]
        : [t('Mühendislik gerinimi [-]'), t('Mühendislik gerilmesi [MPa]')];
    }
    const layout = { ...baseLayout(c), height: 400, xaxis: axis(c, symHtml(xt), false), yaxis: axis(c, symHtml(yt), true),
      hoverlabel: { font: { family: MONO } } };
    void Plotly.react(plot, data, layout, CONFIG);
    if (plot2 && swept.length) {
      // peak force against the first swept size; a second swept size draws one line per value
      const [k1, k2] = swept;
      const groups = new Map<string, CaseRow[]>();
      for (const r of ok) {
        if (partial(r)) continue; // its highest force may not be the peak
        const g = k2 ? `${k2}=${fmt(r.params[k2])}` : t('tepe kuvveti');
        groups.set(g, [...(groups.get(g) ?? []), r]);
      }
      const lines = [...groups.entries()].map(([g, rs], i) => {
        const s = [...rs].sort((a, b) => a.params[k1] - b.params[k1]);
        return { x: s.map((r) => r.params[k1]), y: s.map((r) => (r.outputs.F_max as number) / 1000), mode: 'markers+lines',
          name: g, line: { color: k2 ? PALETTE[i % PALETTE.length] : c.s1, width: 2.2 },
          marker: { size: 9, color: k2 ? PALETTE[i % PALETTE.length] : c.s1, line: { width: 2, color: c.card } },
          hovertemplate: `${symHtml(k1)} %{x}<br>${symHtml('F_max')} %{y:.2f} kN<extra></extra>` };
      });
      void Plotly.react(plot2, lines, { ...baseLayout(c), height: 280, showlegend: !!k2,
        xaxis: axis(c, symHtml(labelOf(k1) + unitOf(k1)), false), yaxis: axis(c, t('Tepe kuvveti [kN]'), true), hoverlabel: { font: { family: MONO } } }, CONFIG);
    }
  });
</script>

<section class="card">
  <h2>{@html symHtml(plate ? 'Kt_net – d/W' : notched ? t('Kuvvet–uzama') : t('Gerilme–gerinim (mühendislik)'))}</h2>
  <div class="plot" bind:this={plot}></div>
  {#if swept.length}
    <h2 class="sub">{@html symHtml(t('Tepe kuvveti – {ölçü}', { ölçü: labelOf(swept[0]) }))}</h2>
    <div class="plot2" bind:this={plot2}></div>
  {/if}
  {#if ov}
    <p class="cmp">{t('Gri noktalı çizgi: karşılaştırılan çalışma ({tarih})', { tarih: tr(ov.label) })}
      <button class="rm" onclick={() => (app.overlay = null)}>{t('Kaldır')}</button></p>
  {/if}
  {#if noTestSize}
    <p class="cmp">{t('Testle karşılaştırma yapılmadı: tarama öncesi ölçülere sahip, çözülmüş bir durum yok.')}</p>
  {/if}
  {#if peak}
    <p class="cmp">{peakHit?.prefix}{@html symInHtml(rich(t('ANSYS tepe kuvveti **`{F}`** kN, test ortalamasından **`%{v}`** farklı (testler: `{a}–{b}` kN)',
      { F: fmt(peak.F_max / 1000), v: fmt(peak.peak_diff_pct), a: fmt(peak.test_peak_min / 1000), b: fmt(peak.test_peak_max / 1000) })))}</p>
  {/if}
  {#if cmp}
    <p class="cmp">{cmpHit?.prefix}{@html symInHtml(rich(cmp.uts_diff_pct == null
      ? t('Test eğrisinden en büyük fark (akma ile UTS arasında, iki eğrinin ortak bölümünde): **`%{v}`**, UTS karşılaştırılmadı: çözüm tepe kuvvetine ulaşmadı', { v: fmt(cmp.max_diff_pct) })
      : t('Test eğrisinden en büyük fark (akma ile UTS arasında, iki eğrinin ortak bölümünde): **`%{v}`**, UTS farkı: **`%{u}`**',
        { v: fmt(cmp.max_diff_pct), u: fmt(cmp.uts_diff_pct) })))}</p>
  {/if}
  {#if cut}
    <p class="cmp">{t('Bu eğri yarım kaldı; karşılaştırma yalnızca çözülen kısım içindir.')}</p>
  {/if}
</section>

<style>
  h2 { margin: 0; padding: 16px 18px 0; font-size: 15px; }
  .rm { padding: 2px 10px; font-size: 12px; margin-left: 8px; }
  .plot { padding: 0 8px; min-height: 400px; }
  h2.sub { font-size: 14px; padding-top: 4px; }
  .plot2 { padding: 0 8px; min-height: 280px; }
  .cmp { margin: 0; padding: 0 18px 16px; font-size: 13px; color: var(--muted); }
  .cmp b { color: var(--ink); }
</style>
