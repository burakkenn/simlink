<script lang="ts">
  import { untrack } from 'svelte';
  import { parseNum } from '../../lib/parse';
  import { lang } from '../../lib/i18n.svelte';

  let { value, onchange, disabled = false, placeholder = '', shown = (v) => v }: {
    value: number | null;
    onchange: (v: number | null) => void;
    disabled?: boolean;
    placeholder?: string;
    /** how a value the box did not get by typing is written (a calculated one is rounded) */
    shown?: (v: number) => number;
  } = $props();

  // The box keeps exactly what the user typed; only parseable numbers reach the store.
  // A language change only swaps the decimal mark.
  const mark = (s: string) => (lang() === 'en' ? s.replace(',', '.') : s.replace('.', ','));
  const show = (v: number | null) => (v === null ? '' : mark(String(shown(v))));
  let text = $state(untrack(() => show(value)));
  let shownLang = untrack(lang);

  $effect(() => {
    const v = value;
    if (v !== parseNum(untrack(() => text))) text = show(v);
  });

  $effect(() => {
    if (lang() === shownLang) return;
    shownLang = lang();
    const now = untrack(() => text);
    if (/^[^.,]*[.,][^.,]*$/.test(now)) text = mark(now); // a thousands separator is left as typed
  });

  function input(e: Event & { currentTarget: HTMLInputElement }) {
    text = e.currentTarget.value;
    const v = parseNum(text);
    if (v !== undefined) onchange(v);
  }
  // left with something that did not become the value: show the value that is used
  function left() {
    if (parseNum(text) !== value && text !== show(value)) text = show(value);
  }
</script>

<input class="mono num" inputmode="decimal" {disabled} {placeholder} value={text} oninput={input} onblur={left} />

<style>
  /* the hint in an empty box must not look like a typed value */
  .num::placeholder { font-family: var(--font-ui); font-style: italic; color: var(--muted); opacity: 0.8; }
</style>
