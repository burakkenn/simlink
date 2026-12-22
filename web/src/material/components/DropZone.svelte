<script lang="ts">
  import { onMount } from 'svelte';
  import Icon from './Icon.svelte';
  import { t, tr } from '../../lib/i18n.svelte';
  import { material as app } from '../lib/store.svelte';
  import { ACCEPT } from '../lib/files';
  import { ago, workLabel, SHOWN } from '../lib/works';

  let dragging = $state(false);
  let depth = 0;
  let picker: HTMLInputElement;
  let tablePicker: HTMLInputElement;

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
  <section class="zone" class:dragging aria-label={t('Dosya bırakma alanı')}>
    <span class="big"><Icon name="upload" size={40} /></span>
    <h2>{t('Çekme deneyi dosyanı buraya bırak')}</h2>
    <p class="hint">{t('ya da seçmek için tıkla. Aynı malzemenin birkaç deneyini birlikte bırakırsan ortalaması alınır.')}</p>
    <p class="fmt mono">CSV · TXT · XLSX</p>
    <div class="actions">
      <button class="primary" onclick={() => picker.click()} disabled={app.busy}>{t('Dosya seç')}</button>
      <button onclick={() => app.loadSample()} disabled={app.busy}>{t('Örnek veriyle dene')}</button>
    </div>
    <div class="table">
      <span class="hint">{t('Test eğrin yok, elinde hazır pekleşme tablosu mu var?')}</span>
      <button onclick={() => tablePicker.click()} disabled={app.busy}>{t('Workbench tablosu yükle')}</button>
    </div>
    {#if app.error && app.error.field === 'file'}
      <p class="err" role="alert">{tr(app.error.message)}</p>
    {:else if app.notice}
      <p class="err" role="status">{tr(app.notice)}</p>
    {/if}
  </section>
  {#if app.recent.length}
    <section class="recent card" aria-label={t('Son çalışmalar')}>
      <h3>{t('Son çalışmalar')}</h3>
      <ul>
        {#each app.recent.slice(0, SHOWN) as w (w.id)}
          {@const l = workLabel(w)}
          <li>
            <button class="item" disabled={app.busy} onclick={() => app.open(w.id)}>
              <span class="ic"><Icon name={w.table ? 'table' : w.specimens.length > 1 ? 'layers' : 'file'} size={16} /></span>
              <span class="txt">
                <span class="t">{l.title}</span>
                <span class="s">{l.sub}</span>
              </span>
              <span class="when">{ago(w.savedAt)}</span>
            </button>
          </li>
        {/each}
      </ul>
      <p class="foot"><Icon name="clock" size={14} /> {t('Kaldığın yerden devam etmek için bir çalışma seç. Çalışma açıkken sayfayı yenilersen kendiliğinden geri açılır.')}</p>
    </section>
  {/if}
{/if}
<input bind:this={picker} type="file" accept={ACCEPT} multiple hidden onchange={picked} />
<input bind:this={tablePicker} type="file" accept=".csv" hidden data-testid="table-file" onchange={tablePicked} />

<style>
  .zone {
    display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px;
    min-height: 360px; padding: 32px; text-align: center;
    border: 2px dashed var(--line); border-radius: var(--radius-card);
    transition: background-color 150ms, border-color 150ms;
  }
  .zone.dragging { background: var(--tint); border-color: var(--accent); }
  .big { color: var(--accent-ink); }
  h2 { margin: 8px 0 0; font-size: 20px; }
  .hint { margin: 0; color: var(--muted); }
  .fmt { margin: 0; font-size: 12px; color: var(--muted); }
  .actions { display: flex; gap: 10px; margin-top: 14px; }
  .table { display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 12px; margin-top: 16px; }
  .err { margin: 10px 0 0; color: var(--warn); }
  .recent { padding: 14px 18px; display: flex; flex-direction: column; gap: 6px; }
  h3 { margin: 0 0 4px; font-size: 11px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: var(--muted); }
  ul { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 2px; }
  .item {
    width: 100%; display: flex; align-items: center; gap: 12px; text-align: left;
    padding: 9px 10px; background: transparent; border-radius: 10px;
  }
  .item:hover:not(:disabled) { background: var(--field); }
  .ic {
    flex: none; display: inline-flex; padding: 7px; border-radius: 9px;
    background: var(--tint); color: var(--accent-ink);
  }
  .txt { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 1px; }
  .t, .s { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .t { font-weight: 600; }
  .s { font-size: 12px; color: var(--muted); }
  .when { flex: none; font-size: 12px; color: var(--muted); }
  .foot { margin: 6px 0 0; display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--muted); }
  .overlay {
    position: fixed; inset: 0; z-index: 10; display: flex; flex-direction: column;
    align-items: center; justify-content: center; gap: 8px; pointer-events: none;
    background: var(--tint); opacity: 0.92; color: var(--accent-ink);
  }
  .overlay p { margin: 0; font-weight: 600; }
</style>
