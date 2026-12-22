import path from 'node:path';
import { expect, type Page } from '@playwright/test';

export const AP50 = (name: string) => path.resolve(process.cwd(), '../docs/veri/AP50', name);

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

/** The tensile specimen of the old tests: Malzeme with the sample test, then "Simülasyona geç →" (ends on Simülasyon › Çekme numunesi). */
export async function openTensile(page: Page): Promise<void> {
  await openStep(page, 'mat');
  await page.getByRole('button', { name: 'Örnek veriyle dene' }).click();
  await expect(page.getByText('GPa').first()).toBeVisible({ timeout: 3000 });
  await page.getByRole('button', { name: 'Simülasyona geç →' }).click();
  await expect(page.getByText('Analiz:')).toBeVisible();
  await expect(page.locator('.sim .summary .vals')).toContainText('GPa');
  // the model shape stays as it was left (the last run of an earlier test may have been flat): start round
  await page.getByRole('group', { name: 'Model şekli' }).getByRole('button', { name: 'Yuvarlak' }).click();
}

/** A box of Numune bilgisi on the Malzeme step. */
export const specimenBox = (page: Page, label: string) => page.locator('.step .specimen .field', { hasText: label });

export const goButton = (page: Page) => page.getByRole('button', { name: /Simülasyona geç →|Go to Simulation →/ });

/** From the empty Malzeme step (either language): the AP50 Workbench table with E = 200 GPa, then on to Simülasyon. */
export async function tableFromMalzeme(page: Page): Promise<void> {
  await page.getByRole('button', { name: /^1 · / }).click();
  await page.getByTestId('table-file').setInputFiles(AP50('AP50_malzeme.csv'));
  await page.locator('.step .field', { hasText: 'E (GPa)' }).locator('input').fill('200');
  await goButton(page).click();
  await expect(page.locator('.sim .summary .vals')).toContainText('200');
}
