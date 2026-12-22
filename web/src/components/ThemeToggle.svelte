<script lang="ts">
  import { t } from '../lib/i18n.svelte';
  import { setTheme, type Theme } from '../lib/theme';

  let { theme = $bindable('light') }: { theme: Theme } = $props();

  function toggle() {
    theme = theme === 'light' ? 'dark' : 'light';
    setTheme(theme);
  }
</script>

<button
  class="word"
  onclick={toggle}
  aria-label={theme === 'light' ? t('Koyu temaya geç') : t('Açık temaya geç')}
>{theme === 'light' ? t('Koyu tema') : t('Açık tema')}</button>
