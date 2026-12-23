<script lang="ts">
  /** One side of Simülasyon with its canvas. The one that is not chosen slides off the screen entirely and then stops working. */
  import { untrack, type Snippet } from 'svelte';
  let { on, from, children }: { on: boolean; from: 'left' | 'right'; children: Snippet } = $props();

  const LEAVE = 420;
  let place = $state<'here' | 'aside' | 'gone'>(untrack(() => (on ? 'here' : 'gone')));
  $effect(() => {
    const now = untrack(() => place);
    if (on && now === 'gone') {
      place = 'aside'; // drawn there once, so that it can slide in
      let id = requestAnimationFrame(() => { id = requestAnimationFrame(() => (place = 'here')); });
      return () => cancelAnimationFrame(id);
    }
    if (on) place = 'here';
    else if (now !== 'gone') {
      place = 'aside';
      const id = setTimeout(() => (place = 'gone'), LEAVE);
      return () => clearTimeout(id);
    }
  });
</script>

<div class="side {from}" class:aside={place === 'aside'} style:display={place === 'gone' ? 'none' : null}>{@render children()}</div>

<style>
  .side { position: fixed; inset: 0; transition: transform 380ms var(--ease-out); }
  .aside.left { transform: translateX(-100%); }
  .aside.right { transform: translateX(100%); }
</style>
