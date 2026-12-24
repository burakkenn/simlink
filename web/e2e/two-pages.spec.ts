import { test, expect, type Page } from '@playwright/test';
import path from 'node:path';
import { goOn, matButton, openMat, openTensile, pick, openInverse, simButton, toSizes } from './steps';
import { slow } from './server';

// The server holds one material for every page. These run after smoke.spec.ts: the ters çözüm stays on the server,
// and its charts would be on the tensile tab of the tests there.
const TRACKED = path.resolve(process.cwd(), '../validation/al6061/T_020_A_1_test.csv');
const summary = (page: Page) => page.locator('.sim .summary');

test.describe('one server, two pages', () => {
  const solve = (page: Page) => page.getByRole('button', { name: 'Çöz', exact: true });
  const status = async (page: Page) => (await page.request.get('/api/run')).json();
  /** Presses Çöz and waits for that run (an older one may still be on screen): the highest stress of the test curve it used. */
  const solveAndGetUts = async (page: Page) => {
    await toSizes(page);
    const before = (await status(page)).folder;
    await solve(page).click();
    await expect.poll(async () => { const j = await status(page); return j.state === 'bitti' && j.folder !== before; }, { timeout: 10_000 * slow }).toBe(true);
    await expect(page.getByText('Bitti', { exact: true })).toBeVisible();
    return Math.max(...((await status(page)).test_curve as [number, number][]).map((p) => p[1]));
  };
  async function secondPage(page: Page): Promise<Page> {
    const two = await page.context().newPage();
    await openMat(two);
    await two.getByRole('button', { name: 'Boş hâle dön' }).click();
    const sent = two.waitForResponse((r) => r.url().endsWith('/api/material/fit'));
    await two.locator('.step input[type=file]').first().setInputFiles(TRACKED);
    await sent;
    return two;
  }

  test('each page solves the material it shows', async ({ page }) => {
    await openTensile(page); // the sample steel, UTS 506 MPa
    const two = await secondPage(page); // the server's material is the aluminium now, UTS 277 MPa
    await expect(summary(page)).toContainText('ornek_celik.csv');
    const uts = Number((await summary(page).locator('.vals').innerText()).match(/UTS\s+(\d+)/)![1]);
    expect(Math.abs((await solveAndGetUts(page)) - uts)).toBeLessThan(1);
    await expect(page.getByRole('complementary').getByRole('alert')).toHaveCount(0);

    await simButton(two).click();
    await pick(two, 'Çekme numunesi');
    await expect(summary(two)).toContainText('T_020_A_1_test.csv');
    expect(await solveAndGetUts(two)).toBeCloseTo(277.08, 1);
    await two.close();
  });

  test('a found curve in use is not silently replaced: Çöz stops and says so', async ({ page }) => {
    await openTensile(page);
    await solveAndGetUts(page);
    await openInverse(page);
    await page.getByRole('button', { name: 'Boyun sonrası eğriyi testten bul' }).click();
    const use = page.getByRole('button', { name: 'Bu eğriyi kullan' });
    await expect(use).toBeVisible({ timeout: 20_000 * slow });
    // on to Simülasyon once more: the finished search is still there
    await matButton(page).click();
    const again = page.waitForResponse((r) => r.url().endsWith('/api/calibrate'));
    await goOn(page);
    expect((await (await again).json()).stale).toBe(false);
    await openInverse(page);
    await use.click();
    await toSizes(page);
    await expect(summary(page)).toContainText('ters çözüm');

    const two = await secondPage(page);
    await toSizes(page);
    const before = (await status(page)).folder;
    await solve(page).click();
    await expect(page.getByRole('complementary').getByRole('alert')).toContainText('Bulunan eğri artık kullanılmıyor');
    await expect(summary(page)).not.toContainText('ters çözüm');
    expect((await status(page)).folder).toBe(before); // nothing was solved
    await openInverse(page);
    await expect(use).toBeVisible(); // and the curve can be taken again
    await two.close();
  });

  test('a second ters çözüm from a found curve: the curve stays in use and the search is not lost', async ({ page }) => {
    const calib = async () => (await page.request.get('/api/calibrate')).json();
    const find = page.getByRole('button', { name: 'Boyun sonrası eğriyi testten bul' });
    await openTensile(page);
    await solveAndGetUts(page);
    await openInverse(page);
    await find.click();
    await page.getByRole('button', { name: 'Bu eğriyi kullan' }).click({ timeout: 20_000 * slow });
    await toSizes(page);
    await expect(summary(page)).toContainText('ters çözüm');
    await openInverse(page);
    const started = page.waitForResponse((r) => r.url().endsWith('/api/calibrate') && r.request().method() === 'POST');
    await find.click();
    expect((await started).ok()).toBe(true);
    // the button is still there for a moment after the press, so the server says when the search is over
    await expect.poll(async () => (await calib()).state, { timeout: 20_000 * slow }).toBe('bitti');
    await expect(find).toBeVisible();
    await toSizes(page);
    await expect(summary(page)).toContainText('ters çözüm');
    await matButton(page).click();
    await goOn(page);
    await toSizes(page);
    await expect(summary(page)).toBeVisible();
    await expect(summary(page)).toContainText('ters çözüm');
    expect(await calib()).toMatchObject({ state: 'bitti', stale: false });

    // another page takes the server's material: Çöz does not go on with the plain curve
    const two = await secondPage(page);
    await toSizes(page);
    const before = (await status(page)).folder;
    await solve(page).click();
    await expect(page.getByRole('complementary').getByRole('alert')).toContainText('Bulunan eğri artık kullanılmıyor');
    expect((await status(page)).folder).toBe(before);
    await two.close();
  });
});
