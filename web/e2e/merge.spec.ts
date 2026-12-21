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
