import { expect, type Page } from '@playwright/test';

/** The test server keeps its settings between tests, so each test sets the step it needs first. */
async function openStep(page: Page, step: 'mat' | 'sim'): Promise<void> {
  const r = await page.request.put('/api/settings', { data: { step } });
  expect(r.ok()).toBe(true);
  await page.goto('/');
}

/** Opens the app on Simülasyon: first the saved step is set to Malzeme (the first-start default), then the button is clicked. */
export async function openSim(page: Page): Promise<void> {
  await openStep(page, 'mat');
  await page.getByRole('button', { name: '2 · Simülasyon' }).click();
  await expect(page.getByText('Analiz:')).toBeVisible();
}

export async function openMat(page: Page): Promise<void> {
  await openStep(page, 'mat');
}
