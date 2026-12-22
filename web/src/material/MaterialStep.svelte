<script lang="ts">
  import { untrack } from 'svelte';
  import TopStrip from './components/TopStrip.svelte';
  import DropZone from './components/DropZone.svelte';
  import RangeControl from './components/RangeControl.svelte';
  import ChartPanel from './components/ChartPanel.svelte';
  import Notes from './components/Notes.svelte';
  import Results from './components/Results.svelte';
  import Specimens from './components/Specimens.svelte';
  import AnsysBox from './components/AnsysBox.svelte';
  import { material as app } from './lib/store.svelte';
  import TableChart from './components/TableChart.svelte';
  import TableValues from './components/TableValues.svelte';
  import Icon from './components/Icon.svelte';
  import { num } from './lib/format';
  import { rich, showLang, t } from '../lib/i18n.svelte';
  import { loadSettings, type Theme } from '../lib/theme';

  /** embedded: the SimLink shell owns the app name, the TR/EN switch and the theme, so they are hidden here. */
  let { embedded = false }: { embedded?: boolean } = $props();

  let theme: Theme = $state('light');
  if (!untrack(() => embedded)) loadSettings().then((s) => { theme = s.theme; showLang(s.lang); });
  // reopens the work that was open before the page was reloaded; the simulation follows it by itself
  void app.restore();

  const res = $derived(app.result);
  const rangeError = $derived(app.error?.field === 'range' ? app.error.message : null);
</script>

<main>
  <TopStrip bind:theme {embedded} />

  <div class="body">
    <div class="left" class:dim={app.pending && !!app.file}>
      {#if app.table}
        <section class="card enter" style="--i:0"><TableChart /></section>
      {:else if app.file}
        <Notes kind="uyarı" />
        {#if app.inputs.E_fixed !== null}
          <section class="card pad enter fixed" style="--i:0">
            <span class="ic"><Icon name="info" size={18} /></span>
            <div>
              {#if app.stale}
                {t('Hesap güncellenemedi. Sonuçlar önceki geçerli girdilere ait.')}
              {:else}
                {@html rich(t('**E sabit: {E} GPa.** E veriden hesaplanmaz; E doğrusu bu eğimle eğrinin ilk yükleme bölümüne oturtulur ve Rp0,2 bu doğruya göre aranır.',
                  { E: num(app.inputs.E_fixed, 1) }))}
              {/if}
              {#if res?.results.E_measured && !app.stale}
                {@const m = res.results.E_measured / 1000}
                <p class="sub">{t('Veriden ölçülen E (karşılaştırma için): {E} GPa · Fark %{v}',
                  { E: num(m, 1), v: num(Math.abs((m - app.inputs.E_fixed) / app.inputs.E_fixed * 100), 0) })}</p>
              {/if}
            </div>
          </section>
        {:else if !app.isAverage}
          <section class="card pad enter" style="--i:0">
            <RangeControl
              value={app.inputs.range}
              auto={res?.auto_range ?? [0, 1]}
              max={res ? Math.ceil(res.stress_max) : 1}
              disabled={!res}
              error={rangeError}
              onchange={(r) => app.setInput('range', r)} />
          </section>
        {/if}
        <section class="card enter" style="--i:1"><ChartPanel /><Notes kind="bilgi" /></section>
      {:else}
        <DropZone />
      {/if}
    </div>
    <aside class="right" class:dim={(app.pending || app.busy) && !!app.file && !!app.result}>
      {#if app.multi}<section class="card enter" style="--i:1"><Specimens /></section>{/if}
      <section class="card enter" style="--i:2">{#if app.table}<TableValues />{:else}<Results />{/if}</section>
      <section class="card enter" style="--i:3"><AnsysBox /></section>
    </aside>
  </div>
  {#if app.hasWork}<DropZone />{/if}
</main>

<style>
  main { max-width: 1280px; margin: 0 auto; padding: 20px 24px; display: flex; flex-direction: column; gap: 16px; }
  .body { display: grid; grid-template-columns: minmax(0, 1fr) 300px; gap: 16px; align-items: start; }
  .left, .right { display: flex; flex-direction: column; gap: 16px; min-width: 0; transition: opacity 150ms; }
  .dim { opacity: 0.55; }
  .pad { padding: 16px 18px; }
  .fixed { display: flex; gap: 10px; align-items: flex-start; }
  .fixed .ic { color: var(--accent-ink); margin-top: 1px; }
  .fixed .sub { margin: 4px 0 0; font-size: 12px; color: var(--muted); }
  .enter { animation: enter 160ms ease-out both; animation-delay: calc(var(--i) * 50ms); }
  @keyframes enter { from { opacity: 0; } to { opacity: 1; } }
  /* mid-size windows keep the results beside the chart; only narrow ones stack */
  @media (max-width: 1099px) { .body { grid-template-columns: minmax(0, 1fr) 260px; } }
  @media (max-width: 899px) { .body { grid-template-columns: minmax(0, 1fr); } }
</style>
