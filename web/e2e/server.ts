import { type ChildProcess, spawn } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { createServer } from 'node:net';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { test } from '@playwright/test';

export const PYTHON = process.env.SL_PYTHON ?? resolve('../.venv/Scripts/python.exe');
/** GitHub's computers have no graphics card: a wait written in a test is this many times longer there */
export const slow = process.env.CI ? 10 : 1;
/** SL_PORT: two halves of the tests at once (--shard=1/2 and 2/2, each with its own --output) */
export const PORT = Number(process.env.SL_PORT ?? 8659);
export const args = (port: number) => ['-m', 'uvicorn', 'webapi.main:app', '--host', '127.0.0.1', '--port', String(port)];

/** One folder for everything this run writes. The process that made it (the config is read again in every worker, which
 *  gets the name) deletes it at its end, when its servers are gone; folders of other runs are left alone. */
if (!process.env.SL_E2E_DIR) {
  const dir = process.env.SL_E2E_DIR = mkdtempSync(join(tmpdir(), 'simlink-e2e-'));
  process.on('exit', () => {
    try { rmSync(dir, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 }); } catch { console.warn(`not deleted: ${dir}`); }
  });
}
const root = process.env.SL_E2E_DIR;

/** Own settings and run folders, and a fake ANSYS (no VPN, no licence). */
export function env(): Record<string, string> {
  const dir = mkdtempSync(join(root, 'server-'));
  return { ...(process.env as Record<string, string>), LOCALAPPDATA: dir, SIMLINK_OUT_ROOT: join(dir, 'runs'), SIMLINK_FAKE_MAPDL: '1', SIMLINK_FAKE_DELAY: '0.05' };
}

const freePort = () => new Promise<number>((ok) => {
  const s = createServer();
  s.listen(0, '127.0.0.1', () => { const { port } = s.address() as { port: number }; s.close(() => ok(port)); });
});

/** Waits until the server answers; one that ended or stays silent is an error of its own, not of the test. */
async function healthy(url: string, server: ChildProcess): Promise<void> {
  for (let i = 0; i < 100; i++) {
    if (await fetch(`${url}/api/health`).then((r) => r.ok, () => false)) return;
    if (server.exitCode !== null) throw new Error(`The test server ended with code ${server.exitCode} before it answered.`);
    await new Promise((r) => setTimeout(r, 200));
  }
  throw new Error(`The test server at ${url} did not answer in 20 s.`);
}

/** A test with a server of its own that has just started: nothing was solved on it, whatever ran before. */
export const fresh = test.extend({
  baseURL: async ({}, use) => {
    const url = `http://127.0.0.1:${await freePort()}`;
    const server: ChildProcess = spawn(PYTHON, args(Number(new URL(url).port)), { cwd: '..', env: env(), stdio: 'ignore' });
    try {
      await healthy(url, server);
      await use(url);
    } finally {
      const gone = new Promise((r) => server.once('exit', r));
      if (server.exitCode === null && server.kill()) await gone; // it holds files of its folder open
    }
  },
});
