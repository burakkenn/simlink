import { defineConfig } from '@playwright/test';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';

// The test server gets its own settings folder so e2e never touches the user's real theme setting.
const settingsDir = mkdtempSync(join(tmpdir(), 'materialfit-e2e-'));

export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  reporter: 'list',
  use: {
    baseURL: 'http://127.0.0.1:8599',
    channel: 'msedge',
    acceptDownloads: true,
  },
  webServer: {
    command: `${process.env.MF_PYTHON ?? resolve('../.venv/Scripts/python.exe')} -m uvicorn server.main:app --host 127.0.0.1 --port 8599`,
    cwd: '..',
    url: 'http://127.0.0.1:8599/api/health',
    reuseExistingServer: false,
    timeout: 30_000,
    env: { ...(process.env as Record<string, string>), LOCALAPPDATA: settingsDir },
  },
});
