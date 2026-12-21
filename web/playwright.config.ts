import { defineConfig } from '@playwright/test';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';

// The test server gets its own settings and run folders, and a fake ANSYS (no VPN, no licence).
const dir = mkdtempSync(join(tmpdir(), 'simlink-e2e-'));

export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  reporter: 'list',
  workers: 1, // the saved step (Malzeme or Simülasyon) is one setting of the test server: parallel tests would fight over it
  use: { baseURL: 'http://127.0.0.1:8659', channel: 'msedge', acceptDownloads: true },
  webServer: {
    command: `${process.env.SL_PYTHON ?? resolve('../.venv/Scripts/python.exe')} -m uvicorn webapi.main:app --host 127.0.0.1 --port 8659`,
    cwd: '..',
    url: 'http://127.0.0.1:8659/api/health',
    reuseExistingServer: false,
    timeout: 30_000,
    env: {
      ...(process.env as Record<string, string>),
      LOCALAPPDATA: dir,
      SIMLINK_OUT_ROOT: join(dir, 'runs'),
      SIMLINK_FAKE_MAPDL: '1',
      SIMLINK_FAKE_DELAY: '0.05',
    },
  },
});
