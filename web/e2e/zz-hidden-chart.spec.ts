import { test, expect } from '@playwright/test';
import { bigChart, matButton, openSim, simButton } from './steps';
import { slow } from './server';

// Runs last (file name): it leaves a finished run on the test server, which the first smoke test would otherwise see.

test('sim chart has the right width after a solve while on Malzeme-first reload', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await openSim(page);
  await page.getByRole('button', { name: 'Çöz' }).click();
  await expect(page.getByText('Bitti', { exact: true })).toBeVisible();
  await matButton(page).click();
  const status = page.waitForResponse((r) => /\/api\/run$/.test(r.url()));
  await page.reload(); // the finished job is drawn while Simülasyon is hidden
  await status;
  await page.waitForTimeout(500);
  await simButton(page).click();
  const plot = (await bigChart(page)).locator('.plot').first();
  await expect(plot.locator('.main-svg').first()).toBeVisible();
  await expect.poll(async () => plot.evaluate((el) => {
    const svg = el.querySelector('.main-svg')!.getBoundingClientRect().width;
    return Math.abs(svg - el.getBoundingClientRect().width);
  }), { timeout: 3000 * slow }).toBeLessThan(20);
});
