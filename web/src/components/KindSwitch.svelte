<script lang="ts">
  /** On the stage: which values colour the specimen, the look inside, and what to know about the picture. */
  import { app } from '../lib/store.svelte';
  import { t } from '../lib/i18n.svelte';

  /** note: why there is no 3D; gap: the 3D has no moment for this point of the curve */
  let { note = null, gap = null }: { note?: string | null; gap?: string | null } = $props();

  const NAMES: Record<string, string> = { vonmises: 'Gerilme (von Mises)', plastic: 'Plastik gerinim', deform: 'Yer değiştirme' };
  const look = $derived(app.look);
  const scene = $derived(note ? null : look.scene);
</script>

<div class="kinds">
  {#if note}<p>{note}</p>
  {:else if look.sceneState === 'loading'}<p role="status">{t('3D sonuç yükleniyor…')}</p>
  {:else if gap}<p role="status">{gap}</p>
  {:else if scene && scene.exaggeration !== 1}<p>{t('uzama büyütülerek gösterilir')}</p>{/if}
  {#if look.kinds.length}<div class="words">
    <div class="group" role="group" aria-label={t('Görüntü türü')}>
      {#each look.kinds as k (k)}
        <button class="word" class:on={k === look.kind} aria-pressed={k === look.kind} onclick={() => (look.kind = k)}>{t(NAMES[k])}</button>
      {/each}
    </div>
    {#if scene?.shape === 'revolve'}
      <button class="word cut" class:on={look.cut} aria-pressed={look.cut} onclick={() => (look.cut = !look.cut)}>{t('İçini göster')}</button>
    {/if}
  </div>{/if}
</div>

<style>
  .kinds { padding: 2px 14px; border-radius: 12px; background: var(--bg); transition: background-color 150ms; }
  .words, .group { display: flex; flex-wrap: wrap; gap: 0 20px; }
  .word { font-size: 16px; }
  .cut { padding-left: 20px; border-radius: 0; border-left: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); }
  .cut.on::after { left: 20px; }
  p { margin: 0; padding: 6px 0; font-size: 14px; color: var(--muted); }
</style>
