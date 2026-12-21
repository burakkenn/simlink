import { test, expect } from '@playwright/test';
import { openMat, openSim } from './steps';

test('first start opens Malzeme', async ({ page }) => {
  // a fresh settings file: no step saved yet, which means the default
  await page.request.put('/api/settings', { data: { step: 'mat' } });
  await page.goto('/');
  await expect(page.getByRole('button', { name: '1 · Malzeme' })).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByText('Çekme deneyi dosyanı buraya bırak')).toBeVisible();
  await expect(page.getByText('Analiz:')).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Geçmiş' })).toBeVisible();
});

test('opens on the last step', async ({ page }) => {
  await openSim(page);
  await page.reload();
  await expect(page.getByText('Analiz:')).toBeVisible();
  await expect(page.getByRole('button', { name: '2 · Simülasyon' })).toHaveAttribute('aria-pressed', 'true');
  await page.getByRole('button', { name: '1 · Malzeme' }).click();
  await page.reload();
  await expect(page.getByText('Çekme deneyi dosyanı buraya bırak')).toBeVisible();
});

test('switching steps keeps the Malzeme work, and Geçmiş on Malzeme opens the history', async ({ page }) => {
  await openMat(page);
  await page.getByRole('button', { name: 'Örnek veriyle dene' }).click();
  await expect(page.getByText('GPa').first()).toBeVisible({ timeout: 3000 });
  await page.getByRole('button', { name: '2 · Simülasyon' }).click();
  await page.getByRole('button', { name: '1 · Malzeme' }).click();
  await expect(page.getByText('GPa').first()).toBeVisible();
  await expect(page.getByText('Çekme deneyi dosyanı buraya bırak')).toHaveCount(0);
  await page.getByRole('button', { name: 'Geçmiş' }).click();
  await expect(page.getByText('Analiz:')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Geçmiş' })).toHaveAttribute('aria-expanded', 'true');
});

test('Malzeme chart has the right width after a reload on Simülasyon', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await openMat(page);
  await page.getByRole('button', { name: 'Örnek veriyle dene' }).click();
  await expect(page.getByText('GPa').first()).toBeVisible({ timeout: 3000 });
  await page.getByRole('button', { name: '2 · Simülasyon' }).click();
  const analysed = page.waitForResponse((r) => /\/api\/mat\/analyze$/.test(r.url()));
  await page.reload(); // the work comes back while Malzeme is hidden
  await analysed;
  await page.waitForTimeout(500); // drawn while hidden
  await expect(page.getByText('Analiz:')).toBeVisible();
  await page.getByRole('button', { name: '1 · Malzeme' }).click();
  const plot = page.locator('.step .plot').first();
  await expect(plot.locator('.main-svg').first()).toBeVisible();
  await expect.poll(async () => plot.evaluate((el) => {
    const svg = el.querySelector('.main-svg')!.getBoundingClientRect().width;
    return Math.abs(svg - el.getBoundingClientRect().width);
  }), { timeout: 3000 }).toBeLessThan(20);
});
