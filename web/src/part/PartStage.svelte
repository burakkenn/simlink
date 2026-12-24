<script lang="ts">
  /** The canvas and its labels around partStage.ts. */
  import { onMount } from 'svelte';
  import { short } from '../lib/format';
  import { parseNum } from '../lib/parse';
  import { t } from '../lib/i18n.svelte';
  import type { Face, Load } from './api';
  import { PartStage, type Box, type StageMode } from './partStage';
  import { arrows, turned, weightArrow } from './shape';
  import { keyOf, sizeText } from './sizes.svelte';
  import { doctor } from './doctor.svelte';
  import { live } from './live.svelte';
  import { part } from './store.svelte';
  import { weightText } from './words';

  let { grab, hover, ok = $bindable(true), stage = $bindable(null), onsign }: {
    /** lies over the part and takes dragging and taps */
    grab: HTMLElement | null;
    hover: number | null;
    ok?: boolean;
    stage?: PartStage | null;
    onsign: (box: Box) => void;
  } = $props();

  let canvas: HTMLCanvasElement, layer: HTMLDivElement;
  let current = $state.raw<PartStage | null>(null);
  onMount(() => {
    const s = new PartStage(canvas, layer);
    s.onlost = () => (ok = false);
    s.onsign = (box) => onsign(box);
    ok = s.ok;
    current = stage = s;
    return () => { s.destroy(); current = stage = null; };
  });

  const mode = $derived<StageMode>(part.screen === 'pick' || !part.shape ? 'pick' : part.screen === 'result' || part.screen === 'mesh' || part.screen === 'live' || part.screen === 'doctor' ? 'result' : 'setup');
  const face = (id: number): Face | undefined => part.face(id);
  const free = $derived(!!part.past && part.amount >= 199.5); // the load was taken away
  const cure = $derived(part.screen === 'doctor' ? doctor.stage : null);
  const shape = $derived(cure?.shape ?? part.shape);
  const plain = $derived(!!cure && !cure.scene);
  const mass = $derived(cure && doctor.now && doctor.shown && part.mass !== null ? part.mass * doctor.shown.volume / doctor.now.volume : part.mass);
  const marks = $derived.by(() => {
    if (plain) return { fixed: [], loads: [], weight: null, changed: cure!.marks };
    if (!shape || part.screen === 'sizes') return { fixed: [], loads: [], weight: null };
    return {
      changed: cure ? [] : undefined,
      weight: free ? null : part.weight && { text: [t('Ağırlık'), weightText(mass).split(', ')[1]].filter(Boolean).join(' '), arrow: weightArrow(shape, part.weight) },
      fixed: part.fixed.flatMap((id) => { const f = face(id); return f ? [{ face: f, text: t('Sabit') }] : []; }),
      loads: (free || part.screen === 'live' ? [] : part.loads).flatMap((q) => {
        const f = face(q.face), v = parseNum(q.text);
        return f ? [{ face: f, text: v ? `${short(v)} ${q.unit}` : '?', arrows: arrows(shape, f, q as Pick<Load, 'unit' | 'dir' | 'sign' | 'way'>) }] : [];
      }),
    };
  });
  const words = (v: number, kind: string) => (kind === 'plastic' ? t('%{v}', { v: short(v) }) : `${short(v)} ${kind === 'deform' ? 'mm' : 'MPa'}`);

  const trying = $derived(part.screen === 'live' && live.state === 'ready');

  const sizing = $derived.by(() => {
    const { key, item, value, edges, changes, made } = part.sizing;
    if (part.screen === 'sweep' && part.range.box) {
      if (part.stands !== part.case) return { edges: [], old: null, key: null, face: null, text: '' };
      const mine = part.range.box.keys[0];
      return { edges: [], old: null, key: null, face: part.view?.faces.find((f) => keyOf(f.id, part.caseMade) === mine) ?? null, text: part.range.text(part.range.steps[part.case]) };
    }
    if (part.screen !== 'sizes') return null;
    return { edges, old: changes.length ? part.fileShape : null, key, face: part.view?.faces.find((f) => keyOf(f.id, made) === key) ?? null, text: item ? sizeText(item.what, value) : '' };
  });
  /** what is chosen, what was changed and what lies under the pointer */
  const sized = $derived.by(() => {
    const sweep = part.screen === 'sweep', keys = sweep ? part.range.box?.keys ?? [] : part.sizing.keys, put = sweep ? {} : part.sizing.put, made = sweep ? part.caseMade : part.sizing.made, out = new Map<number, [string, number]>();
    for (const f of part.view?.faces ?? []) {
      const key = keyOf(f.id, made), share = keys.includes(key) ? 0.88 : f.id === hover ? 0.5 : key in put ? 0.32 : 0;
      if (share) out.set(f.id, ['#ff6b2c', share]);
    }
    return out;
  });

  $effect(() => {
    current?.setShape(shape);
    current?.setMode(mode);
    current?.setMarks(marks, part.tool);
    current?.setSizing(sizing);
    current?.setTones(part.screen === 'sizes' || part.screen === 'sweep' ? sized : part.screen === 'bodies' ? new Map(part.view?.faces.map((f) => { const g = part.groupOf(f.id); return [f.id, [part.groups[g].tone, part.group === null ? 0.62 : part.group === g ? 0.95 : 0.12]]; })) : null);
  });
  $effect(() => current?.setResult(plain ? null : cure?.scene ? cure.scene : trying ? live.scene : mode === 'result' ? part.shown : null, cure ? 'vonmises' : part.kind, cure ? () => `${short(cure!.top)} MPa` : words, !!cure));
  $effect(() => {
    void live.tick;
    current?.setLive(trying ? { at: live.at, dir: turned(live.dir), text: `${short(live.force)} N`, pin: words(part.kind === 'deform' ? live.shift() : live.stress, part.kind),
      dots: live.dots, share: live.share, map: live.map, turnTo: ({ x, y, z }) => live.aim([x, -z, y]) } : null);
  });
  $effect(() => { void shape; const q = plain ? cure : null; current?.setChange(q ? { add: q.add, gone: q.gone } : null); });
  $effect(() => { if (current) current.quiet = part.busy; });
  $effect(() => current?.setAmount(part.amount));
  $effect(() => current?.setHover(hover));
</script>

<canvas bind:this={canvas} class:gone={!ok} aria-hidden="true"></canvas>
<div class="tags" bind:this={layer} aria-hidden="true"></div>

<style>
  canvas { display: block; width: 100%; height: 100%; }
  .gone { display: none; }
  .tags :global(:is(span, i)) { position: fixed; left: 0; top: 0; pointer-events: none; }
  .tags :global(span) { z-index: 1; padding: 3px 9px; border-radius: 8px; color: #fff; font-size: 13px; font-weight: 800; white-space: nowrap; }
  .tags :global(i) { width: 2px; height: 30px; }
  .tags :global(i::after) { content: ''; position: absolute; left: -3px; bottom: -4px; width: 8px; height: 8px; border-radius: 50%; background: inherit; box-shadow: 0 0 0 1.5px #fff; }
  .tags :global(.fix) { background: #3f54b8; }
  .tags :global(.load) { background: #b03d08; }
  .tags :global(.chg) { background: #0b7a5c; }
  .tags :global(.pin) { background: var(--ink); color: var(--bg); }
</style>
