import path from 'node:path';
import { expect, type Locator, type Page } from '@playwright/test';
import { slow } from './server';

export const AP50 = (name: string) => path.resolve(process.cwd(), '../docs/veri/AP50', name);

/** The test server keeps its settings between tests, so each test sets the step it needs first. */
async function openStep(page: Page, step: 'mat' | 'sim'): Promise<void> {
  const r = await page.request.put('/api/settings', { data: { step } });
  expect(r.ok()).toBe(true);
  await page.goto('/');
}

/** A button of the bar, in either language. */
export const matButton = (page: Page) => page.getByRole('button', { name: /^(Malzeme|Material)$/ });
export const simButton = (page: Page) => page.getByRole('button', { name: /^(Simülasyon|Simulation)$/ });

const chooseLink = (page: Page) => page.getByRole('button', { name: /Numune seç|Choose specimen/ });
const examine = (page: Page) => page.getByRole('button', { name: /^(Bunu incele|Examine this)$/ });
/** the link back from an open row */
const pageBack = (page: Page) => page.locator('.sim .page > .word');
const sizesLink = (page: Page) => page.locator('.sim .sum').getByRole('button', { name: /Ölçülere dön|Back to dimensions/ });
/** Simülasyon is open: exactly one of these is on each of its screens, and none on Malzeme. */
export const onSim = (page: Page) => chooseLink(page).or(examine(page)).or(pageBack(page)).or(sizesLink(page));

const historyButton = (page: Page) => page.getByRole('button', { name: /^(Geçmiş|Run history)$/ });
/** Geçmiş is opened, unless it is. Returns its rows, newest first. */
export async function openHistory(page: Page): Promise<Locator> {
  if ((await historyButton(page).getAttribute('aria-expanded')) !== 'true') await historyButton(page).click();
  const list = page.getByRole('region', { name: /^(Geçmiş çalışmalar|Run history)$/ });
  await expect(list).toBeVisible();
  return list.getByRole('listitem');
}
/** It covers the right side: it goes before anything there is used. */
export async function closeHistory(page: Page): Promise<void> {
  if ((await historyButton(page).getAttribute('aria-expanded')) === 'true') await historyButton(page).click();
  await expect(historyButton(page)).toHaveAttribute('aria-expanded', 'false');
}

async function closePage(page: Page): Promise<void> {
  await closeHistory(page);
  if (!await pageBack(page).isVisible()) return;
  await pageBack(page).click();
  await expect(pageBack(page)).toHaveCount(0);
}
/** From any screen of Simülasyon to the sizes of the specimen that is chosen. */
export async function toSizes(page: Page): Promise<void> {
  await expect(onSim(page)).toBeVisible();
  await closePage(page);
  if (await examine(page).isVisible()) await examine(page).click();
  if (await sizesLink(page).isVisible()) await sizesLink(page).click();
  await expect(page.locator('.sim .sizes')).toBeVisible();
}
/** From any screen of Simülasyon to the result. */
export async function toResult(page: Page): Promise<void> {
  await expect(onSim(page)).toBeVisible();
  await closePage(page);
  // after a reload the result opens by itself, maybe between two of these looks
  await expect(async () => {
    if (await sizesLink(page).isVisible()) return;
    await toSizes(page);
    await page.getByRole('button', { name: /^(Sonuç|Results) ›$/ }).click({ timeout: 2000 });
    await expect(sizesLink(page)).toBeVisible({ timeout: 2000 });
  }).toPass({ timeout: 15000 });
}
/** From any screen of Simülasyon: the row `name` of the sizes is opened. Returns its page. */
export async function openRow(page: Page, name: string): Promise<Locator> {
  await toSizes(page);
  await page.locator('.sim .row-link', { hasText: name }).click();
  await expect(page.getByRole('heading', { name, exact: true })).toBeFocused();
  return page.locator('.sim .page');
}
/** From any screen of Simülasyon: the row `name` of the result is opened. Returns its page. */
export async function openResultRow(page: Page, name: string): Promise<Locator> {
  await toResult(page);
  await page.locator('.sim .row-link', { hasText: name }).click();
  await expect(page.getByRole('heading', { name, exact: true })).toBeFocused();
  return page.locator('.sim .page');
}
/** The full chart of the result, in its dialog; Escape closes it. */
export async function bigChart(page: Page): Promise<Locator> {
  await toResult(page);
  await page.getByRole('button', { name: /^(Grafiği büyüt|Enlarge chart)$/ }).click();
  await expect(page.getByRole('dialog').locator('.plot .main-svg').first()).toBeVisible();
  return page.getByRole('dialog');
}
/** The rows of Sonuç tablosu. */
export const tableRows = async (page: Page): Promise<Locator> => (await openResultRow(page, 'Sonuç tablosu')).locator('tbody tr');
/** Ters çözüm: a row of the result; of the sizes while no result belongs to them. */
export async function openInverse(page: Page): Promise<Locator> {
  await expect(onSim(page)).toBeVisible();
  await closePage(page);
  const row = page.locator('.sim .row-link', { hasText: 'Ters çözüm' });
  if (!await row.isVisible()) await toResult(page);
  await row.click();
  await expect(page.getByRole('heading', { name: 'Ters çözüm', exact: true })).toBeFocused();
  return page.locator('.sim .page');
}
/** The result of the last run after the sizes or the material were changed: it is in Geçmiş. */
export async function resultFromHistory(page: Page): Promise<void> {
  await toSizes(page);
  await expect(page.getByRole('button', { name: 'Sonuç ›' })).toHaveCount(0);
  await (await openHistory(page)).getByRole('button', { name: 'Sonucu göster' }).click();
  await expect(historyButton(page)).toHaveAttribute('aria-expanded', 'false');
  await expect(sizesLink(page)).toBeVisible();
}
/** A size with its name, source and error: with a slider on the sizes, a plain box on "Diğer ölçüler". */
export const size = (page: Page, label: string) => page.locator('.sizes .size, .page .grid .field', { hasText: label });
/** Its number box. */
export const sizeBox = (page: Page, label: string) => size(page, label).locator('input:not([type=range])');
/** The specimen on screen, by its name on the sizes and the result. */
export const analysis = (page: Page, name: string) => page.locator('.sim').getByRole('heading', { name, exact: true });

/** From any screen of Simülasyon: the specimen `name` is picked and its sizes open. */
export async function pick(page: Page, name: string): Promise<void> {
  await expect(onSim(page)).toBeVisible();
  await closePage(page);
  if (await sizesLink(page).isVisible()) await sizesLink(page).click();
  if (await chooseLink(page).isVisible()) await chooseLink(page).click();
  const specimen = page.getByRole('button', { name, exact: true });
  await expect(specimen).toBeVisible();
  if ((await specimen.getAttribute('aria-pressed')) !== 'true') await specimen.click();
  await expect(specimen).toHaveAttribute('aria-pressed', 'true');
  await examine(page).click();
  await expect(chooseLink(page)).toBeVisible();
}

/** Opens the app on Simülasyon › Delikli plaka: first the saved step is set to Malzeme (the first-start default), then the button is clicked. */
export async function openSim(page: Page): Promise<void> {
  await openStep(page, 'mat');
  await simButton(page).click();
  await pick(page, 'Delikli plaka');
}

export async function openMat(page: Page): Promise<void> {
  await openStep(page, 'mat');
}

/** The tensile specimen of the old tests: Malzeme with the sample test, then on with the orange button (ends on Simülasyon › Çekme numunesi). */
export async function openTensile(page: Page): Promise<void> {
  await openStep(page, 'mat');
  await page.getByRole('button', { name: 'Örnek veriyle dene' }).click();
  await expect(page.getByText('GPa').first()).toBeVisible({ timeout: 3000 * slow });
  await goOn(page);
  await expect(onSim(page)).toBeVisible();
  await toSizes(page); // a run of an earlier test may be on screen
  await expect(page.locator('.sim .summary .vals')).toContainText('GPa');
  // the model shape stays as it was left (the last run of an earlier test may have been flat): start round
  await page.getByRole('group', { name: 'Model şekli' }).getByRole('button', { name: 'Yuvarlak' }).click();
}

/** the link back from an open row of Malzeme */
const matBack = (page: Page) => page.locator('.step .page > .word');
/** Malzeme shows its results again: an open row is closed. */
export async function closeMatRow(page: Page): Promise<void> {
  if (!await matBack(page).isVisible()) return;
  await matBack(page).click();
  await expect(matBack(page)).toHaveCount(0);
}
/** Malzeme with a material on screen: the row `name` is opened. Returns its page. */
export async function openMatRow(page: Page, name: string): Promise<Locator> {
  await closeMatRow(page);
  await page.locator('.step .row-link', { hasText: name }).click();
  await expect(page.locator('.step').getByRole('heading', { name, exact: true })).toBeFocused();
  return page.locator('.step .page');
}
/** The row that holds the file, its columns, ν, Z and the sizes of the specimen. */
export const FILE_ROW = 'Dosya ve numune bilgisi';

/** A box of Numune bilgisi on the Malzeme step; its row is open. */
export const specimenBox = (page: Page, label: string) => page.locator('.step .specimen .field', { hasText: label });

export const goButton = (page: Page) => page.getByRole('button', { name: /^(Bu malzemeyle simülasyona geç|Go to Simulation with this material)$/ });
/** From any screen of a loaded Malzeme on to Simülasyon, and there to the sizes of the ready specimen. It stays when Malzeme refuses. */
export async function goOn(page: Page): Promise<void> {
  await closeMatRow(page);
  await goButton(page).click();
  const ready = page.getByRole('button', { name: /^(Hazır numuneler|Ready specimens)$/ });
  await expect(ready.or(page.locator('.step .go').getByRole('alert')).first()).toBeVisible();
  if (!await ready.isVisible()) return;
  await ready.click();
  await examine(page).click();
}

/** From the empty Malzeme step (either language): the AP50 Workbench table with E = 200 GPa, then on to Simülasyon. */
export async function tableFromMalzeme(page: Page): Promise<void> {
  await matButton(page).click();
  await page.getByTestId('table-file').setInputFiles(AP50('AP50_malzeme.csv'));
  await page.locator('.step .field', { hasText: 'E (GPa)' }).locator('input').fill('200');
  await goOn(page);
  await expect(onSim(page)).toBeVisible();
  await toSizes(page);
  await expect(page.locator('.sim .summary .vals')).toContainText('200');
}
