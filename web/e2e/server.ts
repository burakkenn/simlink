import { type ChildProcess, spawn } from 'node:child_process';
import { mkdtempSync } from 'node:fs';
import { createServer } from 'node:net';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { test } from '@playwright/test';

export const PYTHON = process.env.SL_PYTHON ?? resolve('../.venv/Scripts/python.exe');
export const args = (port: number) => ['-m', 'uvicorn', 'webapi.main:app', '--host', '127.0.0.1', '--port', String(port)];
/** Own settings and run folders, and a fake ANSYS (no VPN, no licence). */
export function env(): Record<string, string> {
  const dir = mkdtempSync(join(tmpdir(), 'simlink-e2e-'));
  return { ...(process.env as Record<string, string>), LOCALAPPDATA: dir, SIMLINK_OUT_ROOT: join(dir, 'runs'), SIMLINK_FAKE_MAPDL: '1', SIMLINK_FAKE_DELAY: '0.05' };
}

const freePort = () => new Promise<number>((ok) => {
  const s = createServer();
  s.listen(0, '127.0.0.1', () => { const { port } = s.address() as { port: number }; s.close(() => ok(port)); });
});

/** A test with a server of its own that has just started: nothing was solved on it, whatever ran before. */
export const fresh = test.extend({
  baseURL: async ({}, use) => {
    const url = `http://127.0.0.1:${await freePort()}`;
    const server: ChildProcess = spawn(PYTHON, args(Number(new URL(url).port)), { cwd: '..', env: env(), stdio: 'ignore' });
    try {
      for (let i = 0; i < 100 && !await fetch(`${url}/api/health`).then((r) => r.ok, () => false); i++) await new Promise((r) => setTimeout(r, 200));
      await use(url);
    } finally {
      server.kill();
    }
  },
});
