import { test, expect, chromium } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { createServer } from 'node:http';
import type { AddressInfo } from 'node:net';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';

// The launcher copies the old MaterialFit window's browser storage into SimLink's new window. Checked with a
// real Edge and two temporary profiles: what the old one stored, the new one reads at the same address.
const SEED = `
import sys
import runpy
from pathlib import Path
runpy.run_path("launcher.pyw")["seed_profile"](8502, Path(sys.argv[1]))
`;

test('recent works of the old MaterialFit window appear in the SimLink window', async () => {
  const base = mkdtempSync(join(tmpdir(), 'simlink-seed-')); // stands for %LOCALAPPDATA%
  const server = createServer((_, res) => res.end('<!doctype html><title>x</title>'));
  await new Promise<void>((done) => server.listen(0, '127.0.0.1', done));
  const url = `http://127.0.0.1:${(server.address() as AddressInfo).port}/`;
  const inProfile = async <T>(app: string, run: () => T) => {
    const window = await chromium.launchPersistentContext(join(base, app, 'edge-profile-8502'), { channel: 'msedge' });
    try {
      const page = await window.newPage();
      await page.goto(url);
      return await page.evaluate(run);
    } finally {
      await window.close();
    }
  };
  try {
    await inProfile('MaterialFit', () => localStorage.setItem('materialfit.works', '[{"title":"old work"}]'));
    execFileSync(process.env.SL_PYTHON ?? resolve('../.venv/Scripts/python.exe'), ['-c', SEED, join(base, 'SimLink')], { cwd: '..' });
    expect(await inProfile('SimLink', () => localStorage.getItem('materialfit.works'))).toBe('[{"title":"old work"}]');
  } finally {
    server.close();
    rmSync(base, { recursive: true, force: true, maxRetries: 5 });
  }
});
