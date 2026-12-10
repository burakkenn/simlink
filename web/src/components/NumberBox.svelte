<script lang="ts">
  import { untrack } from 'svelte';
  import { parseNum } from '../lib/parse';

  let { value, onchange, disabled = false, placeholder = '' }: {
    value: number | null;
    onchange: (v: number | null) => void;
    disabled?: boolean;
    placeholder?: string;
  } = $props();

  // The box keeps exactly what the user typed; only parseable numbers reach the store.
  // starts from the first value; the effect below keeps it in step with later ones
  let text = $state(untrack(() => (value === null ? '' : String(value))));

  $effect(() => {
    const v = value;
    if (v !== parseNum(untrack(() => text))) text = v === null ? '' : String(v);
  });

  function input(e: Event & { currentTarget: HTMLInputElement }) {
    text = e.currentTarget.value;
    const v = parseNum(text);
    if (v !== undefined) onchange(v);
  }
</script>

<input class="mono" inputmode="decimal" {disabled} {placeholder} value={text} oninput={input} />
