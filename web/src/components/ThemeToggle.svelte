<script lang="ts">
  import { tip } from '../lib/tip';
  import Icon from './Icon.svelte';
  import { t } from '../lib/i18n.svelte';
  import { setTheme, type Theme } from '../lib/theme';

  let { theme = $bindable('light') }: { theme: Theme } = $props();

  function toggle() {
    theme = theme === 'light' ? 'dark' : 'light';
    setTheme(theme);
  }
</script>

<button
  class="toggle"
  onclick={toggle}
  aria-label={theme === 'light' ? t('Koyu temaya geç') : t('Açık temaya geç')}
  use:tip={theme === 'light' ? t('Koyu tema') : t('Açık tema')}
>
  <Icon name={theme === 'light' ? 'moon' : 'sun'} />
</button>

<style>
  .toggle { display: inline-flex; align-items: center; padding: 8px; }
</style>
