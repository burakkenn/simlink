<script lang="ts">
  type Name =
    | 'upload' | 'file' | 'download' | 'warn' | 'check' | 'play' | 'stop';

  const paths: Record<Name, string[]> = {
    upload: ['M12 15V4', 'm7 9 5-5 5 5', 'M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3'],
    file: ['M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z', 'M14 3v5h5'],
    download: ['M12 4v11', 'm7 10 5 5 5-5', 'M4 19h16'],
    warn: ['M12 3 2 20h20z', 'M12 10v4', 'M12 17h.01'],
    check: ['m5 12 5 5 9-10'],
    play: ['M7 5v14l11-7z'],
    stop: ['M7 7h10v10H7z'],
  };

  let { name, size = 18 }: { name: Name; size?: number } = $props();
</script>

<svg
  width={size}
  height={size}
  viewBox="0 0 24 24"
  fill="none"
  stroke="currentColor"
  stroke-width="1.6"
  stroke-linecap="round"
  stroke-linejoin="round"
  aria-hidden="true"
>
  {#each paths[name] as d}
    <path {d} />
  {/each}
</svg>
