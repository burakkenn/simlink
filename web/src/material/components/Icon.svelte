<script lang="ts">
  type Name =
    | 'upload' | 'file' | 'flask' | 'chart' | 'download' | 'copy' | 'table' | 'warn'
    | 'info' | 'check' | 'undo' | 'redo' | 'moon' | 'sun' | 'reset' | 'expand' | 'layers' | 'plus'
    | 'calc' | 'pencil' | 'clock' | 'zoom';

  const paths: Record<Name, string[]> = {
    upload: ['M12 15V4', 'm7 9 5-5 5 5', 'M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3'],
    file: ['M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z', 'M14 3v5h5'],
    flask: ['M10 3v6l-5 9a2 2 0 0 0 1.7 3h10.6a2 2 0 0 0 1.7-3l-5-9V3', 'M9 3h6', 'M7.5 15h9'],
    chart: ['M4 4v16h16', 'm7 15 4-5 3 3 5-6'],
    download: ['M12 4v11', 'm7 10 5 5 5-5', 'M4 19h16'],
    copy: ['M20 10a2 2 0 0 0-2-2h-8a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2z', 'M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2'],
    table: ['M5 4h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z', 'M3 10h18M3 15h18M10 4v16'],
    warn: ['M12 3 2 20h20z', 'M12 10v4', 'M12 17h.01'],
    info: ['M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0z', 'M12 11v5', 'M12 8h.01'],
    check: ['m5 12 5 5 9-10'],
    undo: ['M9 14 4 9l5-5', 'M4 9h10.5a5.5 5.5 0 0 1 0 11H11'],
    redo: ['m15 14 5-5-5-5', 'M20 9H9.5a5.5 5.5 0 0 0 0 11H13'],
    moon: ['M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z'],
    // sun and expand are not in the mockup; drawn in the same style
    sun: ['M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0z', 'M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4'],
    reset: ['M3 12a9 9 0 1 0 3-6.7L3 8', 'M3 3v5h5'],
    plus: ['M12 5v14', 'M5 12h14'],
    layers: ['m12 3 9 5-9 5-9-5z', 'm3 12.5 9 5 9-5', 'm3 17 9 5 9-5'],
    calc: ['M7 3h10a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z', 'M8 7h8v3H8z', 'M8.5 14h.01M12 14h.01M15.5 14h.01M8.5 17.5h.01M12 17.5h.01M15.5 17.5h.01'],
    pencil: ['M4 20h4L19 9l-4-4L4 16z', 'm13.5 6.5 4 4'],
    clock: ['M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0z', 'M12 7v5l3 2'],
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
