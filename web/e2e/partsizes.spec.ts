import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test, expect, type Page } from '@playwright/test';
import { PYTHON, slow } from './server';

// Kendi parçan → Ölçüler: the part gets other sizes and is solved with them (Gmsh is real, ANSYS is not).
let dir: string, step: string;
test.beforeAll(() => {
  dir = mkdtempSync(join(tmpdir(), 'simlink-sizes-'));
  step = join(dir, 'braket.step');
  execFileSync(PYTHON, ['../tests/parts.py', 'bracket', step]);
});
test.afterAll(() => rmSync(dir, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 }));
test.beforeEach(() => { test.setTimeout(60_000 * slow); });
test.afterEach(async ({ page, request }, info) => {
  if (info.status !== info.expectedStatus) console.log('on the page:', await own(page).innerText().catch(() => 'nothing'));
  await request.post('/api/part/stop');
  await expect.poll(async () => ['ANSYS açılıyor', 'çözülüyor'].includes((await (await request.get('/api/part/run')).json()).state), { timeout: 20_000 * slow }).toBe(false);
  await request.put('/api/settings', { data: { step: 'mat', bay: 'ready', theme: 'light', lang: 'tr' } });
});
const own = (page: Page) => page.locator('.own');
const stage = (page: Page) => page.getByRole('group', { name: /^Parça(?!lar$)/ });
const box = (page: Page) => own(page).locator('.now .num input');
const slider = (page: Page) => own(page).locator('.now input[type=range]');

async function open(page: Page): Promise<void> {
  await page.request.put('/api/settings', { data: { step: 'sim', bay: 'own' } });
  await page.goto('/');
  await expect(page.getByRole('group', { name: 'Neyi çözeceksin' }).or(stage(page))).toBeVisible();
  if (await stage(page).isVisible()) await page.getByRole('button', { name: 'Simülasyon' }).click();
  await page.getByTestId('step-file').setInputFiles(step);
  await expect(own(page).locator('.about')).toHaveText(/^braket\.step · 70 × 50 × 70 mm/, { timeout: 10_000 * slow });
}
async function pick(page: Page, name: string): Promise<void> {
  await stage(page).focus();
  for (let i = 0; i < 25; i++) {
    await page.keyboard.press('ArrowDown');
    if ((await own(page).locator('.hidden').textContent()) === name) { await page.keyboard.press('Enter'); return; }
  }
  throw new Error(`no face ${name}`);
}
const enter = (page: Page) => own(page).getByRole('button', { name: /^Ölçüler/ }).click();
const back = (page: Page) => own(page).getByRole('button', { name: '‹ Kendi parçan' }).click();

test('a hole, a pair of holes and a face change; undone they are as in the file', async ({ page }) => {
  await open(page);
  await enter(page);
  await expect(own(page).getByText('Parça dosyadaki gibi.')).toBeVisible();
  await pick(page, 'Delik Ø12 mm');
  await expect(box(page)).toHaveValue('12');
  await expect(slider(page)).toBeEnabled();
  await slider(page).fill('16');
  await expect(own(page).locator('li')).toHaveText([/Delik Ø12 mm\s*Ø12 → Ø16/]);
  await expect(own(page).locator('.tags')).toContainText('Ø16');
  await box(page).fill('60'); // wider than the plate
  await expect(own(page).getByRole('alert')).toHaveText('Bu ölçü parçaya sığmıyor.');
  await expect(own(page).locator('li')).toHaveText([/Ø12 → Ø16/]);
  await pick(page, 'Delik Ø9 mm');
  await expect(own(page).getByRole('button', { name: 'Aynı 2 tanesi' })).toHaveAttribute('aria-pressed', 'true');
  await box(page).fill('11');
  await expect(own(page).locator('li').nth(1)).toHaveText(/Delik Ø9 mm \(2 tane\)\s*Ø9 → Ø11/);
  await own(page).getByRole('button', { name: 'Yalnız bu' }).click();
  await box(page).fill('10');
  await expect(own(page).locator('li')).toHaveCount(3);
  await back(page);
  await expect(own(page).getByRole('button', { name: /^Ölçüler/ })).toContainText('3 değişiklik');
  await enter(page);
  await own(page).getByRole('button', { name: 'Hepsini geri al' }).click();
  await expect(own(page).getByText('Parça dosyadaki gibi.')).toBeVisible();
});

test('solved with a moved face; a change makes the result old, taking it back brings it again', async ({ page }) => {
  await open(page);
  await own(page).getByRole('button', { name: /^Malzeme/ }).click();
  await own(page).getByRole('button', { name: 'Al 6061-T6', exact: true }).click();
  await own(page).getByRole('button', { name: 'Bunu kullan' }).click();
  await enter(page);
  await pick(page, 'Delik Ø12 mm');
  await box(page).fill('18');
  await expect(own(page).locator('li')).toHaveCount(1);
  await back(page);
  await pick(page, 'Düz yüzey 70 × 50 mm');
  await own(page).getByRole('button', { name: 'Yük uygula', exact: true }).click();
  await pick(page, 'Delik Ø18 mm');
  await own(page).getByRole('button', { name: 'Çöz', exact: true }).click();
  await expect(own(page).locator('.verdict')).toBeVisible({ timeout: 40_000 * slow });
  await own(page).getByRole('button', { name: '‹ Yüzeyler' }).click();
  await expect(own(page).getByRole('button', { name: 'Sonuç ›' })).toBeVisible();
  await enter(page);
  await pick(page, 'Delik Ø18 mm');
  await box(page).fill('14');
  await expect(own(page).locator('li')).toHaveText([/Ø12 → Ø14/]);
  await back(page);
  await expect(own(page).getByRole('button', { name: 'Sonuç ›' })).toHaveCount(0);
  await page.reload(); // what was changed is still there
  await expect(own(page).getByRole('button', { name: /^Ölçüler/ })).toContainText('Ø12 → Ø14');
  await enter(page);
  await own(page).locator('li .who').click();
  await box(page).fill('18');
  await expect(own(page).locator('li')).toHaveText([/Ø12 → Ø18/]);
  await back(page);
  await expect(own(page).getByRole('button', { name: 'Sonuç ›' })).toBeVisible();
});

test('the changed part is kept as a STEP file', async ({ page }) => {
  await page.addInitScript(() => { delete (window as unknown as Record<string, unknown>).showSaveFilePicker; });
  await open(page);
  await enter(page);
  await pick(page, 'İç yuvarlatma R6 mm');
  await box(page).fill('0');
  await expect(own(page).locator('li')).toHaveText([/R6 → keskin/]);
  const down = page.waitForEvent('download');
  await own(page).getByRole('button', { name: 'STEP olarak kaydet' }).click();
  const file = await down;
  expect(file.suggestedFilename()).toBe('braket-yeni.step');
  expect(readFileSync((await file.path())!, 'utf8')).toContain('ISO-10303-21');
  await expect(own(page).getByRole('status').filter({ hasText: 'Kaydedildi' })).toBeVisible();
});

test('a tap on an edge rounds it', async ({ page }) => {
  await open(page);
  await enter(page);
  const b = (await stage(page).boundingBox())!;
  await expect.poll(async () => { // the edges are there once the server has said them
    for (let i = 4; i < 26; i++) {
      await page.mouse.click(b.x + b.width / 2 + ((i % 2 ? i : -i) * b.width) / 70, b.y + b.height * 0.62);
      if (await own(page).locator('.now b').filter({ hasText: 'Yeni yuvarlatma' }).count()) return true;
    }
    return false;
  }, { timeout: 25_000 * slow }).toBe(true);
  await expect(slider(page)).toBeEnabled();
  await box(page).fill('2');
  await expect(own(page).locator('li')).toHaveText([/Yeni yuvarlatma\s*keskin → R2/]);
});
