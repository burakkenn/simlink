<script lang="ts">
  /** Files come in here, dropped or picked. Without a material it is the whole screen: the axes that wait for a curve,
   *  and the recent works. */
  import { onMount } from 'svelte';
  import Icon from './Icon.svelte';
  import { t, tr } from '../../lib/i18n.svelte';
  import { material as app } from '../lib/store.svelte';
  import { ACCEPT } from '../lib/files';
  import { ago, workLabel, SHOWN } from '../lib/works';

  /** onfile: other files are about to replace what is open */
  let { onfile }: { onfile: () => void } = $props();

  let dragging = $state(false);
  let depth = 0;
  let picker: HTMLInputElement;
  let adder: HTMLInputElement;
  let tablePicker: HTMLInputElement;
  /** "Numune ekle" */
  export const add = () => adder.click();

  function added() {
    void app.addFiles([...(adder.files ?? [])]);
    adder.value = '';
  }

  function tablePicked() {
    const f = tablePicker.files?.[0];
    if (f) void app.loadTable(f);
    tablePicker.value = '';
  }

  const hasFiles = (e: DragEvent) => !!e.dataTransfer?.types?.includes('Files');

  function onDragEnter(e: DragEvent) {
    if (!hasFiles(e)) return;
    e.preventDefault();
    depth++;
    dragging = true;
  }
  function onDragOver(e: DragEvent) {
    if (!hasFiles(e)) return;
    e.preventDefault(); // required so the drop event fires
    dragging = true;
  }
  function onDragLeave() {
    depth = Math.max(0, depth - 1);
    if (depth === 0) dragging = false;
  }
  function onDrop(e: DragEvent) {
    if (!hasFiles(e)) return;
    e.preventDefault();
    depth = 0;
    dragging = false;
    onfile();
    void app.loadFiles([...(e.dataTransfer?.files ?? [])]);
  }

  onMount(() => {
    window.addEventListener('dragenter', onDragEnter);
    window.addEventListener('dragover', onDragOver);
    window.addEventListener('dragleave', onDragLeave);
    window.addEventListener('drop', onDrop);
    return () => {
      window.removeEventListener('dragenter', onDragEnter);
      window.removeEventListener('dragover', onDragOver);
      window.removeEventListener('dragleave', onDragLeave);
      window.removeEventListener('drop', onDrop);
    };
  });

  function picked() {
    void app.loadFiles([...(picker.files ?? [])]);
    picker.value = '';
  }
</script>

{#if app.hasWork}
  {#if dragging}
    <div class="overlay" aria-hidden="true"><Icon name="upload" size={32} /><p>{t('Yeni dosyayı bırak')}</p></div>
  {/if}
{:else}
  <div class="empty" class:dragging>
    <section class="zone" aria-label={t('Dosya bırakma alanı')}>
      <div class="sheet">
        <!-- the words set the height: the drawing stretches with them, its lines and names keep their size -->
        <svg viewBox="30 30 750 560" preserveAspectRatio="none" aria-hidden="true">
          <path class="axes" d="M30 30V590H780" />
          <path class="curve" d="M30 590L58 190C62 160 90 155 130 145C260 112 400 98 520 98C610 98 660 120 710 152" />
        </svg>
        <span class="axis y" aria-hidden="true">MPa</span><span class="axis x" aria-hidden="true">{t('uzama, %')}</span>
        <div class="say">
          {#if dragging}<h2>{t('Bırak, eğriyi çizeyim')}</h2>
          {:else}
            <h2 tabindex="-1">{t('Çekme deneyi dosyanı buraya bırak')}</h2>
            <p>{t('CSV, TXT ya da XLSX. Aynı malzemenin birkaç deneyini birlikte bırakırsan ortalaması alınır.')}</p>
            <div class="actions">
              <button class="primary" onclick={() => picker.click()} disabled={app.busy}>{t('Dosya seç')}</button>
              <button onclick={() => app.loadSample()} disabled={app.busy}>{t('Örnek veriyle dene')}</button>
            </div>
            <p class="table">{t('Elinde hazır pekleşme tablosu mu var?')}
              <button class="link" onclick={() => tablePicker.click()} disabled={app.busy}>{t('Workbench tablosu yükle')}</button></p>
            {#if app.error}<p class="err" role="alert">{tr(app.error.message)}</p>
            {:else if app.notice}<p class="notice" role="status">{tr(app.notice)}</p>
            {:else if app.busy}<p role="status">{t('Hesaplanıyor…')}</p>{/if}
          {/if}
        </div>
      </div>
    </section>
    {#if app.recent.length}
      <section class="recent" aria-label={t('Son çalışmalar')}>
        <h2>{t('Son çalışmalar')}</h2>
        <ul>
          {#each app.recent.slice(0, SHOWN) as w (w.id)}
            {@const l = workLabel(w)}
            <li>
              <button class="item" disabled={app.busy} onclick={() => app.open(w.id)}>
                <span class="txt"><b>{l.title}</b><small>{l.sub}</small></span>
                <span class="when">{ago(w.savedAt)}</span>
                <svg width="7" height="12" viewBox="0 0 7 12" aria-hidden="true"><path d="M1 1l5 5-5 5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" /></svg>
              </button>
            </li>
          {/each}
        </ul>
        <p class="hint">{t('Kaldığın yerden devam etmek için bir çalışma seç. Çalışma açıkken sayfayı yenilersen kendiliğinden geri açılır.')}</p>
      </section>
    {/if}
  </div>
{/if}
<input bind:this={picker} type="file" accept={ACCEPT} multiple hidden onchange={picked} />
<input bind:this={adder} type="file" accept={ACCEPT} multiple hidden onchange={added} />
<input bind:this={tablePicker} type="file" accept=".csv" hidden data-testid="table-file" onchange={tablePicked} />

<style>
  .empty { display: grid; grid-template-columns: minmax(0, 1fr) var(--panel); min-height: calc(100vh - var(--bar)); }
  .zone { padding: 16px 12px 16px var(--edge); }
  /* the proportions of the picture, taller when the words need it; under the axis there is room for its name */
  .sheet { position: relative; width: min(100%, (100vh - var(--bar) - 32px) * 790 / 640); aspect-ratio: 790 / 640; container-type: inline-size; }
  .sheet svg { position: absolute; inset: 30px 10px 44px 30px; width: calc(100% - 40px); height: calc(100% - 74px); overflow: visible; }
  path { vector-effect: non-scaling-stroke; }
  .axes { fill: none; stroke: var(--muted); stroke-width: 1.2; }
  /* decoration: the words say the same */
  .curve { fill: none; stroke: color-mix(in srgb, var(--muted) 45%, var(--bg)); stroke-width: 5; stroke-dasharray: 2 13; stroke-linecap: round; transition: stroke 150ms; }
  .dragging .curve { stroke: var(--accent); }
  .axis { position: absolute; font-size: 14px; line-height: 18px; color: var(--muted); }
  .axis.y { left: 42px; top: 24px; }
  .axis.x { right: 10px; bottom: 20px; }
  .say { position: relative; margin-left: 24%; padding: 29.6cqw 0 58px; width: 71%; }
  h2 { margin: 0; font-size: clamp(27px, 5.3cqw, 52px); font-weight: 800; letter-spacing: -0.04em; line-height: 1.08; max-width: 12.6em; outline: none; }
  :global([lang='en']) h2 { text-wrap: balance; } /* the Turkish one breaks as in the picture by itself */
  p { margin: 12px 0 0; font-size: 16px; line-height: 1.5; color: var(--muted); }
  .actions { display: flex; flex-wrap: wrap; gap: 12px; margin-top: clamp(12px, 2.6cqw, 22px); }
  .actions button { min-height: 52px; padding: 8px 28px; border-radius: 14px; font-size: 16px; font-weight: 700; }
  .actions button:not(.primary) { border: 1.5px solid var(--ink); background: none; }
  .table { margin-top: clamp(10px, 2.4cqw, 20px); font-size: 14px; }
  .err { font-weight: 600; color: var(--bad); }
  .notice { font-weight: 600; color: var(--warn); }

  .recent { align-self: center; padding: 0 var(--edge) 40px 24px; }
  .recent h2 { width: fit-content; margin-bottom: 10px; font-size: 34px; letter-spacing: -0.035em; }
  ul { list-style: none; margin: 0; padding: 0; }
  li { border-top: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); }
  li:last-child { border-bottom: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); }
  .item { width: 100%; display: flex; align-items: center; gap: 10px; min-height: 69px; padding: 10px 2px; border-radius: 0; background: none; text-align: left; }
  .item:hover:not(:disabled) { background: none; }
  .item:hover b { text-decoration: underline; text-underline-offset: 4px; }
  .txt { flex: 1; min-width: 0; display: flex; flex-direction: column; }
  b, small { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  b { font-size: 16px; font-weight: 700; }
  .hint { margin-top: 10px; font-size: 13px; }
  small, .when { font-size: 14px; color: var(--muted); }
  .when, .item svg { flex: none; }
  @media (max-width: 999px) {
    .empty { grid-template-columns: minmax(0, 1fr); align-content: start; }
    .zone { padding-right: var(--edge); }
    .sheet { width: min(100%, 700px); }
    .recent { align-self: start; padding: 8px var(--edge) 32px; }
  }

  .overlay {
    position: fixed; inset: 0; z-index: 10; display: flex; flex-direction: column;
    align-items: center; justify-content: center; gap: 8px; pointer-events: none;
    background: color-mix(in srgb, var(--bg) 92%, transparent); color: var(--ink);
  }
  .overlay p { margin: 0; font-size: 34px; font-weight: 800; letter-spacing: -0.035em; color: var(--ink); }
</style>
