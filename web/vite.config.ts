import { defineConfig } from 'vitest/config';
import { svelte } from '@sveltejs/vite-plugin-svelte';

export default defineConfig({
  plugins: [svelte()],
  build: { outDir: 'dist', emptyOutDir: true, chunkSizeWarningLimit: 1500 }, // Plotly is one big local chunk
  server: { proxy: { '/api': 'http://127.0.0.1:8651' } },
  test: { include: ['src/**/*.test.ts'] },
});
