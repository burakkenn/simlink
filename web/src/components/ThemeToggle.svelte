<script lang="ts">
  import Icon from './Icon.svelte';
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
  aria-label={theme === 'light' ? 'Koyu temaya geç' : 'Açık temaya geç'}
  title={theme === 'light' ? 'Koyu tema' : 'Açık tema'}
>
  <Icon name={theme === 'light' ? 'moon' : 'sun'} />
</button>

<style>
  .toggle { display: inline-flex; align-items: center; padding: 8px; }
</style>
