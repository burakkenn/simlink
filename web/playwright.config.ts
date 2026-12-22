import { defineConfig } from '@playwright/test';
import { args, env, PYTHON } from './e2e/server';

export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  reporter: 'list',
  workers: 1, // the saved step (Malzeme or Simülasyon) is one setting of the test server: parallel tests would fight over it
  use: { baseURL: 'http://127.0.0.1:8659', channel: 'msedge', acceptDownloads: true },
  webServer: {
    command: `${PYTHON} ${args(8659).join(' ')}`,
    cwd: '..',
    url: 'http://127.0.0.1:8659/api/health',
    reuseExistingServer: false,
    timeout: 30_000,
    env: env(),
  },
});
