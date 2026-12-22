<script lang="ts">
  /** "Seç": the specimens float on the stage behind; a real button lies over each. Without 3D the buttons carry silhouettes. */
  import { onMount } from 'svelte';
  import Silhouette from './Silhouette.svelte';
  import { app } from '../lib/store.svelte';
  import { t, tr } from '../lib/i18n.svelte';
  import { isTensile, TEMPLATE_NAMES } from '../lib/view';
  import type { TemplateKey } from '../lib/api';
  import type { Place, StageSpecimen } from '../stage/stage';

  interface Props {
    specimens: StageSpecimen[];
    /** where the stage draws them */
    places: Place[];
    /** false: there is no 3D */
    solid: boolean;
    /** the specimen under the pointer or the keyboard focus */
    onhover: (key: TemplateKey | null) => void;
  }
  let { specimens, places, solid, onhover }: Props = $props();

  const ABOUT: Record<TemplateKey, string> = {
    plate: 'Ortasında delik olan plaka çekilir. Gerilme deliğin iki yanında yığılır.',
    tensile: 'Yuvarlak çubuk uzar, sonra ortasından incelir. Buna boyun verme denir.',
    flat: 'Levhadan kesilen yassı çubuk uzar, sonra ortasından daralır ve incelir.',
    notched: 'Çubuğun ortasına çentik açılmış. Çentik keskinleştikçe yük dar bir yere toplanır.',
  };
  /** round and flat are one specimen here, with a choice of shape */
  const nameOf = (key: TemplateKey) => t(TEMPLATE_NAMES[key === 'flat' ? 'tensile' : key]);
  const chosen = $derived(app.templateKey);

  const buttons: (HTMLButtonElement | undefined)[] = $state([]);
  const focusOn = (i: number) => buttons[i]?.focus({ preventScroll: true });
  // coming back from the sizes: the arrow keys work at once (Geçmiş, opened from Malzeme, keeps the focus)
  onMount(() => { if (!app.historyOpen) focusOn(specimens.findIndex((s) => s.key === chosen)); });
  onMount(() => () => onhover(null));

  function press(key: TemplateKey) {
    if (key === chosen) app.show('sizes');
    else app.selectTemplate(key);
  }

  function onkeydown(e: KeyboardEvent) {
    const move = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (!move || app.historyOpen || e.ctrlKey || e.altKey || e.metaKey || e.shiftKey) return;
    const from = buttons.indexOf(e.target as HTMLButtonElement);
    if (from < 0 && e.target !== document.body) return; // another control is in use
    e.preventDefault();
    const to = (from < 0 ? specimens.findIndex((s) => s.key === chosen) : from) + move;
    if (!specimens[to]) return;
    app.selectTemplate(specimens[to].key);
    focusOn(to);
  }

  /** The button covers the specimen with a little air around it. */
  function over(key: TemplateKey): string | undefined {
    const p = places.find((x) => x.key === key);
    if (!p) return undefined;
    const width = Math.max(p.width + 24, 64);
    return `left:${p.x + p.width / 2 - width / 2}px;top:${p.y - 12}px;width:${width}px;height:${p.height + 24}px`;
  }
</script>

<svelte:window {onkeydown} />

<div class="pick">
  <div class="specimens" class:drawn={!solid} role="group" aria-label={t('Numune seç')}>
    {#each specimens as s, i (i)}
      {#if !solid || places.some((p) => p.key === s.key)}
        <button bind:this={buttons[i]} class="specimen" aria-label={nameOf(s.key)} aria-pressed={s.key === chosen} style={solid ? over(s.key) : undefined}
          onclick={() => press(s.key)}
          onpointerenter={(e) => { if (e.pointerType === 'mouse') onhover(s.key); }} onpointerleave={() => onhover(null)}
          onfocus={(e) => { if (e.currentTarget.matches(':focus-visible')) onhover(s.key); }} onblur={() => onhover(null)}>
          {#if !solid}<Silhouette key={s.key} params={s.params} />{/if}
        </button>
      {/if}
    {/each}
  </div>

  <div class="foot">
    <div class="about">
      <div aria-live="polite">
        <h2>{nameOf(chosen)}</h2>
        <p>{t(ABOUT[chosen])}</p>
      </div>
      {#if app.error?.field === 'genel'}<p class="err" role="alert">{tr(app.error.message)}</p>{/if}
    </div>
    <div class="acts">
      {#if isTensile(chosen)}
        <div class="shape" role="group" aria-label={t('Model şekli')}>
          <button class="word" class:on={app.modelShape === 'round'} aria-pressed={app.modelShape === 'round'} onclick={() => app.setModelShape('round')}>{t('Yuvarlak')}</button>
          <button class="word" class:on={app.modelShape === 'flat'} aria-pressed={app.modelShape === 'flat'} onclick={() => app.setModelShape('flat')}>{t('Yassı')}</button>
        </div>
      {/if}
      <button class="primary go" onclick={() => app.show('sizes')}>{t('Bunu incele')}</button>
    </div>
  </div>
</div>

<style>
  .specimen { position: fixed; z-index: 1; padding: 0; border-radius: 14px; background: none; color: var(--muted); }
  .specimen:hover:not(:disabled) { background: none; }
  .specimen:active:not(:disabled) { transform: none; }
  .drawn { position: fixed; z-index: 1; inset: calc(var(--bar) + 2vh) 12% 28%; display: flex; justify-content: space-around; }
  .drawn .specimen { position: static; width: 22%; padding: 8px; transition: color 200ms; }
  .drawn .specimen[aria-pressed='true'], .drawn .specimen:hover { color: var(--ink); }

  .foot { position: fixed; z-index: 2; inset: auto 0 0; display: flex; align-items: flex-end; justify-content: space-between; gap: 20px;
    padding: 0 var(--edge) clamp(16px, 4.8vh, 44px); pointer-events: none; }
  .foot button { pointer-events: auto; }
  h2 { margin: 0; font-size: clamp(30px, min(5vw, 9vh), 68px); font-weight: 800; letter-spacing: -0.035em; line-height: 1.05; }
  p { margin: 8px 0 0; max-width: 29em; font-size: 18px; line-height: 1.5; color: var(--muted); }
  .err { color: var(--bad); }
  .acts { display: flex; align-items: center; gap: 36px; flex: none; }
  .shape { display: flex; gap: 26px; }
  .shape button { font-size: 20px; }
  .go { min-height: 54px; padding: 12px 28px; font-size: 18px; font-weight: 800; }
  @media (max-width: 999px) { p { font-size: 16px; } .acts { gap: 24px; } }
</style>
