<script lang="ts">
  import { tip } from '../lib/tip';
  import { lang, setLang, type Lang } from '../lib/i18n.svelte';

  const LANGS: [Lang, string, string][] = [['tr', 'TR', 'Türkçe'], ['en', 'EN', 'English']];
</script>

<div class="lang" role="group" aria-label="Dil / Language">
  {#each LANGS as [code, short, name], i (code)}
    {#if i}<span aria-hidden="true">/</span>{/if}
    <button type="button" class="word" class:on={lang() === code} aria-pressed={lang() === code} use:tip={name} lang={code}
      onclick={() => setLang(code)}>{short}</button>
  {/each}
</div>

<style>
  .lang { display: inline-flex; align-items: center; gap: 6px; flex: none; color: var(--muted); font-size: 18px; }
  .lang button { min-width: 26px; }
  .lang button.on { font-weight: 800; }
  .lang button.on::after { content: none; } /* a setting, not a place: no underline */
</style>
