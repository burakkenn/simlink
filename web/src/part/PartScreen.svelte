<script lang="ts">
  /** Every screen of "Kendi parçan" over its stage. */
  import { tick, untrack } from 'svelte';
  import { app } from '../lib/store.svelte';
  import { t, tr } from '../lib/i18n.svelte';
  import { bodyName } from './bodies';
  import BodiesPage from './BodiesPage.svelte';
  import Bays from './Bays.svelte';
  import MaterialPage from './MaterialPage.svelte';
  import Crowd from './Crowd.svelte';
  import ManyPage from './ManyPage.svelte';
  import CrackPage from './CrackPage.svelte';
  import { crack } from './crack.svelte';
  import { live } from './live.svelte';
  import DoctorPage from './DoctorPage.svelte';
  import { doctor } from './doctor.svelte';
  import LivePage from './LivePage.svelte';
  import PartMesh from './PartMesh.svelte';
  import PartResult from './PartResult.svelte';
  import PartStageView from './PartStage.svelte';
  import type { Box, PartStage } from './partStage';
  import Side from './Side.svelte';
  import SizesPage from './SizesPage.svelte';
  import SetupPanel from './SetupPanel.svelte';
  import SweepResult from './SweepResult.svelte';
  import ToolPage from './ToolPage.svelte';
  import ToolRow from './ToolRow.svelte';
  import { part } from './store.svelte';
  import { faceName } from './words';

  /** this side is chosen; otherwise only its canvas is there, until it has slid away */
  let { on }: { on: boolean } = $props();

  let grab = $state<HTMLElement | null>(null);
  let panel = $state<HTMLElement>();
  let input = $state<HTMLInputElement>();
  let stage = $state.raw<PartStage | null>(null);
  let solid = $state(true);
  let sign = $state<Box | null>(null);
  let hover = $state<number | null>(null);
  let over = $state(false);

  /** the screens with the four tools over the part */
  const tooled = $derived(!!part.row && ['result', 'tool', 'live', 'crack', 'doctor', 'many'].includes(part.screen));
  const marking = $derived(part.screen === 'crack');
  $effect(() => (stage && grab ? stage.attach(grab, { tap: (id) => part.tap(id), hover: (id) => (hover = id), edge: (key) => part.sizing.pick(key), spot: marking ? (p) => crack.tap(p) : undefined }) : undefined));
  $effect(() => { void part.sceneKey; if (on && (part.screen === 'result' || part.screen === 'mesh')) untrack(() => void part.loadScene()); });
  // a result that no longer belongs to what is chosen is not shown
  $effect(() => { if ((part.screen === 'result' || part.screen === 'mesh' || part.screen === 'tool') && !part.row && !part.busy) part.go('setup'); });

  $effect(() => { if (part.screen === 'live' && !part.liveKey) part.go('result'); });
  $effect(() => { if (part.screen === 'crack' && !part.crackKey) part.go('result'); });
  $effect(() => { if (part.screen === 'many' && !part.manyKey) part.go('result'); });
  $effect(() => { if (part.screen === 'doctor' && !part.doctorKey) part.go('result'); });
  $effect(() => { if (part.screen === 'sweep' && !part.swept && !part.busy) part.go('setup'); });
  $effect(() => { void part.range.asks; untrack(() => part.range.check()); });

  /** the load is put on slowly the first time */
  let ramped = '';
  $effect(() => {
    if (part.screen !== 'result' || !part.scene || ramped === part.sceneKey) return;
    ramped = part.sceneKey;
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const from = performance.now(), full = untrack(() => part.full);
    let set = part.amount = 0, id = 0, going = true;
    const run = (now: number) => {
      if (part.amount !== set) { going = false; return; } // the slider was taken
      const q = Math.min(1, Math.max(0, (now - from) / 1300));
      set = part.amount = full * (1 - (1 - q) ** 3);
      if (q < 1) id = requestAnimationFrame(run);
      else going = false;
    };
    id = requestAnimationFrame(run);
    return () => { cancelAnimationFrame(id); if (going && untrack(() => part.amount) === set) part.amount = part.full; };
  });

  /** The keyboard goes on from the heading of the new screen. */
  let was: string = part.screen;
  $effect(() => {
    const now = part.screen + (part.screen === 'result' && part.past ? ' past' : part.screen === 'tool' ? ` ${part.extra}` : ''), before = was;
    was = now;
    if (!on || now === before) return;
    void tick().then(() => {
      if (panel) panel.scrollTop = 0;
      document.querySelector<HTMLElement>(now === 'pick' ? '.own [data-pick]' : '.own .panel h2')?.focus({ preventScroll: true });
    });
  });

  function choose(files: FileList | null | undefined) {
    const file = files?.[0];
    if (file) void part.open(file);
    if (input) input.value = ''; // the same file can be chosen again
  }
  const carries = (e: DragEvent) => on && app.step === 'sim' && !!e.dataTransfer?.types.includes('Files');
  function ondragover(e: DragEvent) { if (carries(e)) { e.preventDefault(); over = true; } }
  function ondrop(e: DragEvent) {
    over = false;
    if (!carries(e)) return;
    e.preventDefault();
    if (part.busy) part.error = 'Parça çözülüyor. Önce bitmesini bekle ya da durdur.';
    else {
      part.go('pick'); // where the reading and what is wrong with the file are shown
      choose(e.dataTransfer?.files);
    }
  }

  /** Arrows turn the part; up and down go through its faces and Enter takes the one that is lit. */
  function onkeydown(e: KeyboardEvent) {
    if (e.ctrlKey || e.altKey || e.metaKey) return;
    const faces = part.view?.faces ?? [], step = { ArrowUp: -1, ArrowDown: 1 }[e.key];
    const turn = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[e.key];
    if (part.screen === 'live' && e.shiftKey && turn) live.nudge(turn[0], turn[1]);
    else if (part.screen === 'crack' && crack.spot && e.shiftKey && turn) crack.nudge(turn[0], turn[1]);
    else if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') stage?.turn(e.key === 'ArrowLeft' ? -1 : 1);
    else if (step && (part.screen === 'setup' || part.screen === 'sizes') && faces.length) {
      const at = faces.findIndex((f) => f.id === hover);
      const next = faces[at < 0 ? (step > 0 ? 0 : faces.length - 1) : (at + step + faces.length) % faces.length];
      hover = next.id;
      stage?.show(next);
    } else if ((e.key === 'Enter' || e.key === ' ') && hover !== null) part.tap(hover);
    else return;
    e.preventDefault();
  }
  const lit = $derived(hover === null ? null : part.face(hover));
</script>

<svelte:window {ondragover} {ondrop} ondragleave={(e) => { if (!e.relatedTarget) over = false; }} onpagehide={() => part.keep()} />

<div class="own" class:over class:tooled>
  <Side {on} from="left"><PartStageView {grab} {hover} bind:ok={solid} bind:stage onsign={(b) => (sign = b)} /></Side>
  {#if on}
    <input bind:this={input} class="file" type="file" accept=".step,.stp" tabindex="-1" aria-hidden="true" data-testid="step-file" onchange={(e) => choose(e.currentTarget.files)} />
    {#if part.screen === 'pick'}
      <Bays />
      {#if solid && sign && !part.opening}
        <button class="hit" tabindex="-1" aria-hidden="true" onclick={() => input?.click()}
          style:left={`${sign.left - 12}px`} style:top={`${sign.top - 12}px`} style:width={`${sign.width + 24}px`} style:height={`${sign.height + 24}px`}></button>
      {/if}
      <div class="foot">
        <div>
          <h2>{t('Kendi parçan')}</h2>
          <p>{t('STEP dosyanı aç, nereden tutulduğunu ve nereden yüklendiğini parçanın üstünde göster.')}</p>
          <div aria-live="polite">
            {#if part.opening}<p class="now">{t('{dosya} okunuyor…', { dosya: part.opening })}</p>{/if}
          </div>
          {#if part.error}<p class="err" role="alert">{tr(part.error)}</p>{/if}
        </div>
        <div class="acts">
          {#if part.view && !part.opening}<button class="word" onclick={() => part.go('setup')}>{t('Açık parçaya dön')} ›</button>{/if}
          <button class="primary" data-pick disabled={!!part.opening} onclick={() => input?.click()}>{t('STEP dosyası seç')}</button>
        </div>
      </div>
    {:else}
      {#if part.screen === 'many'}<div class="beside">{#key part.shape}<Crowd />{/key}</div>
      {:else}
      <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
      <div class="beside" bind:this={grab} tabindex="0" role="group" {onkeydown} onblur={() => (hover = null)}
        aria-label={part.screen === 'setup' || part.screen === 'sizes' ? t('Parça: sürükle ya da sol ve sağ okla çevir, dokunarak ya da yukarı ve aşağı okla yüzey seç, Enter ile onayla') : part.screen === 'crack' && !crack.spot ? t('Parça: sürükle ya da sol ve sağ okla çevir, kırılan yere dokun') : part.screen === 'live' || part.screen === 'crack' ? t('Parçayı çevir: sürükle ya da sol ve sağ ok tuşlarını kullan. Yükü çevir: topu sürükle ya da Shift ile ok tuşlarını kullan') : t('Parçayı çevir: sürükle ya da sol ve sağ ok tuşlarını kullan')}>
        {#if !solid}<p class="flat">{t('3D görüntü bu ekranda çizilemiyor. Yüzey seçmek için 3D gerekir.')}</p>{/if}
      </div>
      {/if}
      <span class="hidden" aria-live="polite">{lit && (part.screen === 'setup' || part.screen === 'sizes') ? [part.bodyOf(lit) && bodyName(part.bodyOf(lit)!), faceName(lit)].filter(Boolean).join(': ') : ''}</span>
      {#if tooled}<ToolRow />{/if}
      {#if ((part.screen === 'result' || part.screen === 'tool') && part.scene) || part.screen === 'live'}
        <div class="kinds" role="group" aria-label={t('Görüntü türü')}>
          <button class="word" class:on={part.kind === 'vonmises'} aria-pressed={part.kind === 'vonmises'} onclick={() => (part.kind = 'vonmises')}>{t('Gerilme (von Mises)')}</button>
          {#if part.past}<button class="word" class:on={part.kind === 'plastic'} aria-pressed={part.kind === 'plastic'} onclick={() => (part.kind = 'plastic')}>{t('Kalıcı şekil değişimi')}</button>{/if}
          <button class="word" class:on={part.kind === 'deform'} aria-pressed={part.kind === 'deform'} onclick={() => (part.kind = 'deform')}>{t('Yer değiştirme')}</button>
        </div>
      {/if}
      {#if part.screen === 'doctor' && doctor.pick}
        <div class="kinds" role="group" aria-label={t('Parçada ne görünsün?')}>
          {#each [['shape', 'Değişiklik'], ['before', 'Eski gerilme'], ['after', 'Yeni gerilme']] as const as [look, name] (look)}
            <button class="word" class:on={doctor.look === look} aria-pressed={doctor.look === look} onclick={() => doctor.see(look)}>{t(name)}</button>
          {/each}
        </div>
      {/if}
      <div class="panel" bind:this={panel}>
        <div class="inner" data-menu>
          {#if part.screen === 'setup'}<SetupPanel />
          {:else if part.screen === 'material'}<MaterialPage />
          {:else if part.screen === 'sizes'}<SizesPage />
          {:else if part.screen === 'sweep'}<SweepResult />
          {:else if part.screen === 'bodies'}<BodiesPage />
          {:else if part.screen === 'mesh'}<PartMesh />
          {:else if part.screen === 'live'}<LivePage />
          {:else if part.screen === 'doctor'}<DoctorPage />
          {:else if part.screen === 'crack'}<CrackPage />
          {:else if part.screen === 'many'}<ManyPage />
          {:else if part.screen === 'tool'}<ToolPage />
          {:else}<PartResult />{/if}
        </div>
      </div>
    {/if}
  {/if}
</div>

<style>
  .over::after { content: ''; position: fixed; z-index: 5; inset: calc(var(--bar) + 4px) 12px 12px; border: 3px dashed var(--accent); border-radius: 18px; pointer-events: none; }
  .file { position: fixed; width: 1px; height: 1px; opacity: 0; pointer-events: none; }
  .hidden { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .hit { position: fixed; z-index: 1; padding: 0; border-radius: 14px; background: none; }
  .hit:hover:not(:disabled) { background: none; }
  .hit:active:not(:disabled) { transform: none; }

  .foot { position: fixed; z-index: 2; inset: auto 0 0; display: flex; align-items: flex-end; justify-content: space-between; gap: 20px;
    padding: 0 var(--edge) 76px; pointer-events: none; }
  .foot button { pointer-events: auto; }
  .foot h2 { margin: 0; font-size: clamp(30px, min(5vw, 9vh), 68px); font-weight: 800; letter-spacing: -0.035em; line-height: 1.05; }
  .foot p { margin: 8px 0 0; max-width: 29em; font-size: 18px; line-height: 1.5; color: var(--muted); overflow-wrap: anywhere; }
  .foot .now { color: var(--ink); font-weight: 700; }
  .foot .err { color: var(--bad); }
  .acts { display: flex; align-items: center; gap: 36px; flex: none; }
  .acts .primary { min-height: 54px; padding: 12px 28px; font-size: 18px; font-weight: 800; }

  .beside { position: fixed; inset: var(--bar) var(--panel) 0 0; cursor: grab; border-radius: 14px; }
  .tooled .beside { top: calc(var(--bar) + 88px); }
  .beside:active { cursor: grabbing; }
  .beside:focus-visible { outline-offset: -6px; }
  .flat { margin: 30vh auto 0; max-width: 24em; padding: 0 var(--edge); font-size: 16px; color: var(--muted); text-align: center; }
  .kinds { position: fixed; left: calc(var(--edge) - 14px); bottom: 20px; display: flex; flex-wrap: wrap; gap: 0 20px; padding: 2px 14px; border-radius: 12px; background: var(--bg); }
  .kinds button { font-size: 16px; }
  .panel { position: fixed; inset: var(--bar) 0 var(--dock, 0px) auto; width: var(--panel); display: flex; padding: 0 var(--edge) 0 24px; overflow-y: auto; background: var(--bg);
    transition: background-color 150ms; }
  /* it starts at the top, so its heading stands still from screen to screen; the screen fills the panel, so Çöz can stand at the bottom */
  .inner { display: flex; flex-direction: column; width: 100%; min-width: 0; min-height: 100%; padding: clamp(6px, 3vh, 32px) 0 0; }
  .inner > :global(*) { flex: 1 0 auto; }
  .inner:not(:has(:global(.solve-foot))) { padding-bottom: 16px; }
  @media (min-width: 1000px) { /* choosing faces: only their list scrolls */
    .inner:has(:global(.setup)) { height: 100%; }
    .inner > :global(.setup) { flex: 1 1 0; }
  }

  /* shared by the four panels */
  .panel :global(.screen) { display: flex; flex-direction: column; gap: 12px; }
  .panel :global(.nav) { display: flex; justify-content: space-between; margin-bottom: -8px; }
  .panel :global(.nav .word) { font-size: 16px; }
  .panel :global(h2) { margin: 0; font-size: 34px; font-weight: 800; letter-spacing: -0.035em; line-height: 1.1; outline: none; }
  .panel :global(p) { margin: 0; }
  .panel :global(.small) { font-size: 13px; color: var(--muted); }
  .panel :global(.err) { font-size: 14px; line-height: 1.4; color: var(--bad); }
  .panel :global(.wide) { width: 100%; min-height: 50px; font-size: 16px; font-weight: 800; }
  .panel :global(.wide:disabled) { opacity: 1; background: var(--field); color: var(--muted); }
  .panel :global(input:not([type='range'])) { background: var(--card); border-color: var(--muted); font-size: 16px; font-weight: 700; min-height: 44px; }
  .panel :global(input:not([type='range']):focus) { outline: 3px solid var(--ink); outline-offset: 0; border-color: var(--ink); box-shadow: none; }
  .panel :global(input[aria-invalid='true']) { border: 2px solid var(--bad); }

  @media (max-width: 999px) {
    .foot { flex-direction: column; align-items: stretch; }
    .foot p { font-size: 16px; }
    .acts { flex-direction: column-reverse; align-items: stretch; gap: 4px; }
    .beside { inset: var(--bar) 0 50%; }
    .tooled .beside { top: calc(var(--bar) + 50px); }
    .kinds { bottom: 50%; }
    .panel { inset: 50% 0 var(--dock, 0px); width: auto; padding: 0 var(--edge); }
    .inner { max-width: 620px; margin: 0 auto; }
    .panel :global(h2) { font-size: 28px; }
  }
</style>
