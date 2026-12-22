<script lang="ts">
  type Name =
    | 'upload' | 'download' | 'copy' | 'table' | 'warn' | 'info' | 'check' | 'undo' | 'redo' | 'plus' | 'zoom' | 'expand';

  const paths: Record<Name, string[]> = {
    upload: ['M12 15V4', 'm7 9 5-5 5 5', 'M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3'],
    download: ['M12 4v11', 'm7 10 5 5 5-5', 'M4 19h16'],
    copy: ['M20 10a2 2 0 0 0-2-2h-8a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2z', 'M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2'],
    table: ['M5 4h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z', 'M3 10h18M3 15h18M10 4v16'],
    warn: ['M12 3 2 20h20z', 'M12 10v4', 'M12 17h.01'],
    info: ['M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0z', 'M12 11v5', 'M12 8h.01'],
    check: ['m5 12 5 5 9-10'],
    undo: ['M9 14 4 9l5-5', 'M4 9h10.5a5.5 5.5 0 0 1 0 11H11'],
    redo: ['m15 14 5-5-5-5', 'M20 9H9.5a5.5 5.5 0 0 0 0 11H13'],
    plus: ['M12 5v14', 'M5 12h14'],
    zoom: ['M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 0 1 13 0z', 'm15.5 15.5 5 5', 'M10.5 7.8v5.4M7.8 10.5h5.4'],
    expand: ['M14 4h6v6', 'M10 20H4v-6', 'M20 4l-7 7', 'M4 20l7-7'],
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
