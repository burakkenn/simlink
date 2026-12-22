<script lang="ts">
  /** The canvas around stage.ts. Without WebGL `fallback` takes its place; every other control keeps working. */
  import { onMount, type Snippet } from 'svelte';
  import type { TemplateKey } from '../lib/api';
  import type { Scene3D } from './result';
  import { Stage, type Mode, type Place, type StageSpecimen } from './stage';

  interface Props {
    specimens: StageSpecimen[];
    selected: TemplateKey;
    mode: Mode;
    /** a decoded result (decodeScene) of the selected specimen; keep it in $state.raw */
    scene?: Scene3D | null;
    kind?: string;
    /** fractional curve index (plate: 0..1); default: the end */
    load?: number;
    cut?: boolean;
    hover?: TemplateKey | null;
    zoom?: number;
    /** the element that takes dragging and the wheel */
    drag?: HTMLElement | null;
    onlayout?: (places: Place[]) => void;
    /** for `turn` and `exaggerated` */
    stage?: Stage | null;
    /** false: no WebGL, or it was lost */
    ok?: boolean;
    fallback?: Snippet;
  }
  let {
    specimens, selected, mode, scene = null, kind = 'vonmises', load = Infinity, cut = false, hover = null,
    zoom = $bindable(1), drag = null, onlayout, stage = $bindable(null), ok = $bindable(true), fallback,
  }: Props = $props();

  let canvas: HTMLCanvasElement;
  let current = $state.raw<Stage | null>(null);

  onMount(() => {
    const s = new Stage(canvas);
    s.onLost(() => (ok = false));
    s.onZoom((z) => (zoom = z));
    s.onLayout((places) => onlayout?.(places));
    ok = s.ok;
    current = stage = s;
    return () => {
      s.destroy();
      current = stage = null;
    };
  });

  $effect(() => current?.setSpecimens(specimens));
  $effect(() => { // one effect, so a result always lands on the specimen it was given for
    current?.select(selected, mode);
    current?.setResult(scene, kind);
    current?.setLoad(load);
  });
  $effect(() => current?.setCut(cut));
  $effect(() => current?.setHover(hover));
  $effect(() => current?.setZoom(zoom));
  $effect(() => (current && drag ? current.attachDrag(drag) : undefined));
</script>

<canvas bind:this={canvas} class:gone={!ok} aria-hidden="true"></canvas>
{#if !ok}{@render fallback?.()}{/if}

<style>
  canvas { display: block; width: 100%; height: 100%; }
  .gone { display: none; }
</style>
