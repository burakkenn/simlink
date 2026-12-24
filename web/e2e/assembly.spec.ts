import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test, expect, type Page } from '@playwright/test';
import { PYTHON, slow } from './server';
import { openHistory } from './steps';

// An assembly in Kendi parçan (Gmsh is real, ANSYS is not).
let dir: string, step: string;
test.beforeAll(() => {
  dir = mkdtempSync(join(tmpdir(), 'simlink-assembly-'));
  step = join(dir, 'montaj.step');
  execFileSync(PYTHON, ['../tests/parts.py', 'joint', step]);
});
test.afterAll(() => rmSync(dir, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 }));
test.afterEach(async ({ request }) => {
  await request.post('/api/part/stop');
  await expect.poll(async () => ['ANSYS açılıyor', 'çözülüyor'].includes((await (await request.get('/api/part/run')).json()).state), { timeout: 20_000 * slow }).toBe(false);
  await request.put('/api/settings', { data: { step: 'mat', bay: 'ready', theme: 'light', lang: 'tr' } });
});

const own = (page: Page) => page.locator('.own');
const row = (page: Page, name: string) => own(page).locator('button.who, button.tr').filter({ hasText: new RegExp(`^\\s*${name}`) });
const joint = (page: Page, name: string, kind: string) => own(page).getByRole('group', { name }).getByRole('button', { name: kind, exact: true });

async function open(page: Page): Promise<void> {
  await page.request.put('/api/settings', { data: { step: 'sim', bay: 'own' } });
  await page.goto('/');
  await page.getByTestId('step-file').setInputFiles(step);
  await expect(own(page).locator('.about')).toHaveText(/^montaj\.step/, { timeout: 15_000 * slow });
}
async function material(page: Page, part: string, name: string): Promise<void> {
  await own(page).getByRole('button', { name: `${part} malzemesini seç` }).click();
  await own(page).getByRole('button', { name, exact: true }).click();
  await own(page).getByRole('button', { name: 'Bunu kullan' }).click();
  await expect(own(page).getByRole('heading', { name: 'Parçalar' })).toBeFocused();
}
async function choose(page: Page, tool: 'Sabitle' | 'Yük uygula', name: string, nth = 0): Promise<void> {
  await own(page).getByRole('button', { name: tool, exact: true }).click();
  await page.getByRole('group', { name: /^Parça(?!lar$)/ }).focus();
  for (let i = 0; i < 60; i++) {
    await page.keyboard.press('ArrowDown');
    if ((await own(page).locator('.hidden').textContent()) === name && nth-- === 0) { await page.keyboard.press('Enter'); return; }
  }
  throw new Error(`no face ${name}`);
}

for (const [name, size] of [['wide', { width: 1500, height: 900 }], ['narrow', { width: 390, height: 844 }]] as const) {
  test(`an assembly is given materials and joints, solved, looked at part by part and opened again: ${name}`, async ({ page }) => {
    test.setTimeout(120_000 * slow);
    await page.setViewportSize(size);
    await page.request.put('/api/settings', { data: { theme: 'dark' } });
    const fits = async (where: string) => {
      const wrong = await page.evaluate(() => [...document.querySelectorAll<HTMLElement>('.own :is(h2, h3, p, b, small, button, input, label, table, li)')].filter((e) => {
        const r = e.getBoundingClientRect();
        return r.width && !e.closest('.scroll, .hidden') && !e.matches('.file') && (r.left < -1 || r.right > innerWidth + 1 || e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).display !== 'inline');
      }).map((e) => `${e.tagName} ${e.textContent?.slice(0, 40)}`));
      expect(wrong, where).toEqual([]);
    };
    await open(page);
    await expect(own(page).locator('.material')).toContainText('6 parça, 7 bağlantı');
    await fits('setup');
    await own(page).locator('.material').click();
    await expect(own(page).locator('li')).toHaveCount(4 + 4);
    await material(page, 'Taban', 'Al 6061-T6');
    for (const p of ['Braket', 'Cıvata', 'Somun']) await material(page, p, 'S235 çeliği');
    await expect(row(page, 'Cıvata \\(2 adet\\)')).toContainText('S235 çeliği · akma 235 MPa');
    await row(page, 'Braket').click();
    await expect(row(page, 'Braket')).toHaveAttribute('aria-pressed', 'true');
    await joint(page, 'Taban – Braket', 'Ayrılabilir').click();
    await joint(page, 'Braket – Cıvata', 'Ayrılabilir').click();
    await fits('parts');
    await page.keyboard.press('Escape');
    await choose(page, 'Sabitle', 'Taban: Düz yüzey 80 × 12 mm');
    await choose(page, 'Yük uygula', 'Braket: Delik Ø12 mm');
    const solve = own(page).getByRole('button', { name: 'Çöz', exact: true });
    await expect(solve).toBeDisabled();
    await expect(own(page).getByText(/^Braket hiçbir sabit yüzeye bağlı değil/)).toBeVisible();
    await own(page).locator('.material').click();
    await joint(page, 'Braket – Cıvata', 'Yapışık').click();
    await page.keyboard.press('Escape');
    await page.reload(); // what was chosen stays
    await expect(own(page).locator('.material')).toContainText('Bazı bağlantılar ayrılabilir');
    await solve.click();
    await expect(page.getByRole('img', { name: /^Renk ölçeği/ })).toBeVisible({ timeout: 40_000 * slow });
    await expect(own(page).locator('button.tr')).toHaveCount(4);
    await expect(own(page).getByText(/sıkılması\) hesapta yok/)).toBeVisible();
    await fits('result');
    const scale = page.getByRole('img', { name: /^Renk ölçeği/ }), all = await scale.getAttribute('aria-label');
    await row(page, 'Somun').click();
    await expect(scale).not.toHaveAttribute('aria-label', all!);
    await expect(own(page).getByText('Aynı satıra yeniden bas')).toBeVisible();
    await row(page, 'Somun').click();
    await expect(scale).toHaveAttribute('aria-label', all!);
    await own(page).getByRole('button', { name: '‹ Yüzeyler' }).click();
    await own(page).locator('li input').first().fill('1500'); // now the run is not what is open
    const old = (await openHistory(page)).first();
    await expect(old).toContainText('montaj.step');
    await old.getByRole('button', { name: 'Aç' }).click();
    await expect(own(page).locator('button.tr')).toHaveCount(4, { timeout: 15_000 * slow });
  });
}
