<script lang="ts">
  import { segPill } from '../lib/segPill';
  import { tip } from '../lib/tip';
  import { lang, setLang, type Lang } from '../lib/i18n.svelte';

  const LANGS: [Lang, string, string][] = [['tr', 'TR', 'Türkçe'], ['en', 'EN', 'English']];
</script>

<div class="lang" role="group" aria-label="Dil / Language" use:segPill={'button.on'}>
  {#each LANGS as [code, short, name] (code)}
    <button type="button" class:on={lang() === code} aria-pressed={lang() === code} use:tip={name} lang={code}
      onclick={() => setLang(code)}>{short}</button>
  {/each}
</div>

<style>
  .lang { display: inline-flex; gap: 2px; padding: 3px; border-radius: 999px; background: var(--field); flex: none; }
  .lang button { padding: 4px 10px; font-size: 12px; font-weight: 600; background: transparent; color: var(--muted); }
  .lang button.on { color: var(--tab-active-ink); }
</style>
