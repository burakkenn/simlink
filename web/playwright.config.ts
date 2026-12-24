import { defineConfig } from '@playwright/test';
import { args, env, PORT, PYTHON } from './e2e/server';

// GitHub's computers have no graphics card: the 3D is drawn by the processor there and everything takes several times longer
const slow = process.env.CI ? 10 : 1;

export default defineConfig({
  testDir: './e2e',
  timeout: 30_000 * slow,
  expect: { timeout: 5_000 * slow },
  reporter: 'list',
  workers: 1, // the saved step (Malzeme or Simülasyon) is one setting of the test server: parallel tests would fight over it
  use: { baseURL: `http://127.0.0.1:${PORT}`, channel: 'msedge', acceptDownloads: true },
  webServer: {
    command: `${PYTHON} ${args(PORT).join(' ')}`,
    cwd: '..',
    url: `http://127.0.0.1:${PORT}/api/health`,
    reuseExistingServer: false,
    timeout: 30_000,
    env: env(),
  },
});
