import { test, expect, type Page } from '@playwright/test';
import { existsSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { AP50, analysis, closeMatRow, FILE_ROW, goButton, goOn, matButton, onSim, openMat, openMatRow, openResultRow, openRow, openSim, openTensile, pick, simButton, size, specimenBox, resultFromHistory, tableFromMalzeme, toSizes } from './steps';
import { slow } from './server';

test('first start opens Malzeme', async ({ page }) => {
  // a fresh settings file: no step saved yet, which means the default
  await page.request.put('/api/settings', { data: { step: 'mat' } });
  await page.goto('/');
  await expect(matButton(page)).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByText('Çekme deneyi dosyanı buraya bırak')).toBeVisible();
  await expect(onSim(page)).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Geçmiş' })).toBeVisible();
});

test('opens on the last step', async ({ page }) => {
  await openSim(page);
  await page.reload();
  await expect(onSim(page)).toBeVisible();
  await expect(simButton(page)).toHaveAttribute('aria-pressed', 'true');
  await matButton(page).click();
  await page.reload();
  await expect(page.getByText('Çekme deneyi dosyanı buraya bırak')).toBeVisible();
});

test('switching steps keeps the Malzeme work, and Geçmiş on Malzeme opens the history', async ({ page }) => {
  await openMat(page);
  await page.getByRole('button', { name: 'Örnek veriyle dene' }).click();
  await expect(page.getByText('GPa').first()).toBeVisible({ timeout: 3000 * slow });
  await simButton(page).click();
  await matButton(page).click();
  await expect(page.getByText('GPa').first()).toBeVisible();
  await expect(page.getByText('Çekme deneyi dosyanı buraya bırak')).toHaveCount(0);
  await page.getByRole('button', { name: 'Geçmiş' }).click();
  await expect(onSim(page)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Geçmiş' })).toHaveAttribute('aria-expanded', 'true');
});

test('Malzeme chart has the right width after a reload on Simülasyon', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await openMat(page);
  await page.getByRole('button', { name: 'Örnek veriyle dene' }).click();
  await expect(page.getByText('GPa').first()).toBeVisible({ timeout: 3000 * slow });
  await simButton(page).click();
  const analysed = page.waitForResponse((r) => /\/api\/mat\/analyze$/.test(r.url()));
  await page.reload(); // the work comes back while Malzeme is hidden
  await analysed;
  await page.waitForTimeout(500); // drawn while hidden
  await expect(onSim(page)).toBeVisible();
  await matButton(page).click();
  const plot = page.locator('.step .plot').first();
  await expect(plot.locator('.main-svg').first()).toBeVisible();
  await expect.poll(async () => plot.evaluate((el) => {
    const svg = el.querySelector('.main-svg')!.getBoundingClientRect().width;
    return Math.abs(svg - el.getBoundingClientRect().width);
  }), { timeout: 3000 * slow }).toBeLessThan(20);
});

const T020 = (n: number) => path.resolve(process.cwd(), `../validation/material/raw/al6061/${n === 1 ? 'T_020_A_1_001_022_03' : 'T_020_A_2_002_024_04'}.csv`);
// the raw test data is not in the repository (validation/material/raw), so a fresh checkout skips these
const needRaw = () => test.skip(!existsSync(T020(1)), 'raw validation data not present');
// the same specimen's processed curve, which is tracked: the hand-off is checked on a fresh checkout too
const TRACKED = path.resolve(process.cwd(), '../validation/al6061/T_020_A_1_test.csv');
const summary = (page: Page) => page.locator('.sim .summary');

test.describe('hand-off', () => {
  test.afterEach(async ({ request }) => { await request.put('/api/settings', { data: { lang: 'tr' } }); });

  test('Malzeme → Simülasyona geç → Çekme numunesi ready', async ({ page }) => {
    await openMat(page);
    const go = goButton(page);
    await expect(page.getByRole('button', { name: 'Dosya seç' })).toBeVisible();
    await expect(go).toHaveCount(0); // nothing to go on with
    let release!: () => void;
    const held = new Promise<void>((r) => { release = r; });
    await page.route('**/api/mat/analyze', async (r) => { await held; await r.continue(); });
    await page.locator('.step input[type=file]').first().setInputFiles(TRACKED);
    await expect(go).toBeDisabled(); // the file is there, its results are not
    await expect(go).toHaveAttribute('aria-description', 'Önce bir test yükle ve sonucu gör.');
    release();
    await expect(page.getByText('GPa').first()).toBeVisible({ timeout: 5000 * slow });
    await expect(go).toBeEnabled();
    // what Malzeme shows is what the summary repeats
    const shown = async (label: string) => (await page.locator('.step .results .row', { hasText: label }).first().locator('.val').innerText()).replace(/\s*(±.*)?(GPa|MPa)\s*$/s, '').trim();
    const E = await shown('E'), uts = await shown('UTS');
    await go.click();
    await expect(onSim(page)).toBeVisible();
    await expect(analysis(page, 'Çekme numunesi')).toBeVisible();
    await expect(summary(page)).toContainText('T_020_A_1');
    await expect(summary(page).locator('.vals')).toContainText(`E ${E}`);
    await expect(summary(page).locator('.vals')).toContainText(`UTS ${uts}`);
    await expect(summary(page)).toContainText('Pekleşme tablosu, numune ölçüleri ve test eğrisi Malzeme adımından geldi.');
    await expect(page.getByText('Malzeme hazır')).toHaveCount(0); // no file loading on this tab
    await expect(page.getByRole('button', { name: 'Çöz', exact: true })).toBeEnabled();
    await summary(page).getByRole('button', { name: 'değiştir' }).click();
    await expect(matButton(page)).toHaveAttribute('aria-pressed', 'true');
  });

  test('material change keeps the solved results as they were', async ({ page }) => {
    await openMat(page);
    await page.locator('.step input[type=file]').first().setInputFiles(TRACKED);
    await expect(page.getByText('GPa').first()).toBeVisible({ timeout: 5000 * slow });
    await goOn(page);
    await expect(summary(page)).toContainText('T_020_A_1');
    await page.getByRole('button', { name: 'Çöz', exact: true }).click();
    await expect(page.getByText('Bitti', { exact: true })).toBeVisible();
    const rowsBefore = await (await openResultRow(page, 'Sonuç tablosu')).locator('tbody').innerText();
    const testCurve = async () => (await page.request.get('/api/run')).json().then((j) => JSON.stringify(j.test_curve));
    const curveBefore = await testCurve();
    await toSizes(page);
    const eBefore = await summary(page).locator('.vals').innerText();

    await matButton(page).click();
    await openMatRow(page, 'E hesap aralığı');
    const lo = page.getByLabel('Başlangıç (MPa)');
    const resent = page.waitForResponse((r) => r.url().endsWith('/api/material/fit'), { timeout: 5000 * slow });
    await lo.fill('60');
    await lo.press('Enter');
    const answer = await resent;
    expect(answer.request().postDataJSON().single.range[0]).toBe(60);
    const E = (await answer.json()).E as number; // the material the server now holds
    await simButton(page).click();
    await expect.poll(async () => summary(page).locator('.vals').innerText()).not.toBe(eBefore); // the summary follows Malzeme
    await expect(summary(page).locator('.vals')).toContainText(`E ${(E / 1000).toFixed(1).replace('.', ',')} GPa`);
    await expect(page.getByRole('button', { name: 'Çöz', exact: true })).toBeEnabled();
    await resultFromHistory(page);
    // the run on screen keeps the material it was solved with
    expect(await (await openResultRow(page, 'Sonuç tablosu')).locator('tbody').innerText()).toBe(rowsBefore);
    expect(await testCurve()).toBe(curveBefore);
  });

  test('empty Simülasyon points to Malzeme', async ({ page }) => {
    await openSim(page);
    await pick(page, 'Çekme numunesi');
    await expect(summary(page)).toContainText('Önce Malzeme adımında bir test ya da tablo yükle');
    await expect(page.getByRole('button', { name: 'Çöz', exact: true })).toBeDisabled();
    await expect(page.getByText('Önce Malzeme adımında bir test yükle.')).toBeVisible();
    await summary(page).getByRole('button', { name: 'Malzeme adımına git' }).click();
    await expect(matButton(page)).toHaveAttribute('aria-pressed', 'true');
  });

  test('an average comes over as one material; its name is translated', async ({ page }) => {
    needRaw();
    await openMat(page);
    await page.locator('.step input[type=file]').first().setInputFiles([T020(1), T020(2)]);
    await expect(page.getByText('Ortalama (2 numune)')).toBeVisible({ timeout: 5000 * slow });
    await goOn(page);
    await expect(summary(page)).toContainText('Ortalama (2 numune)');
    await page.getByRole('button', { name: 'EN', exact: true }).click();
    await expect(summary(page)).toContainText('Average (2 specimens)');
    await expect(summary(page).getByRole('button', { name: 'change', exact: true })).toBeVisible();
    await matButton(page).click();
    await expect(goButton(page)).toBeEnabled();
  });

  test('emptying Malzeme empties the summary', async ({ page }) => {
    await openTensile(page);
    await matButton(page).click();
    await page.getByRole('button', { name: 'Boş hâle dön' }).click();
    await simButton(page).click();
    await expect(summary(page)).toContainText('Önce Malzeme adımında bir test ya da tablo yükle');
    await expect(page.getByRole('button', { name: 'Çöz', exact: true })).toBeDisabled();
  });

  test('a refused hand-off says why and stays on Malzeme', async ({ page }) => {
    await page.route('**/api/material/fit', (route) => route.fulfill({
      status: 422, json: { error: { message: 'Bu eğriden malzeme kurulamadı.', field: 'material' } } }));
    await openMat(page);
    await page.getByRole('button', { name: 'Örnek veriyle dene' }).click();
    const refusal = page.getByRole('alert').filter({ hasText: 'Bu eğriden malzeme kurulamadı.' });
    // sent by itself: Simülasyon says why, the Malzeme step stays quiet
    await simButton(page).click();
    await pick(page, 'Çekme numunesi');
    await expect(summary(page).getByRole('alert')).toContainText('Bu eğriden malzeme kurulamadı.');
    await matButton(page).click();
    await expect(goButton(page)).toBeEnabled();
    await expect(page.locator('.step').filter({ has: refusal })).toHaveCount(0);
    await goOn(page);
    await expect(page.locator('.step').getByRole('alert').filter({ hasText: 'Bu eğriden malzeme kurulamadı.' })).toBeVisible();
    await expect(matButton(page)).toHaveAttribute('aria-pressed', 'true');
  });

  test('Çöz waits while the new material is on its way', async ({ page }) => {
    await openTensile(page);
    let release!: () => void;
    const held = new Promise<void>((r) => { release = r; });
    await page.route('**/api/material/fit', async (route) => { await held; await route.continue(); });
    await matButton(page).click();
    await openMatRow(page, FILE_ROW);
    await page.getByLabel('Poisson ν').fill('0,33');
    await simButton(page).click();
    const solve = page.getByRole('button', { name: 'Çöz', exact: true });
    await expect(solve).toBeDisabled();
    await expect(page.getByRole('complementary').getByText('Malzeme güncelleniyor…')).toBeVisible();
    await expect(summary(page)).toHaveClass(/dim/);
    release();
    await expect(solve).toBeEnabled();
    await expect(summary(page)).not.toHaveClass(/dim/);
    await expect(summary(page).locator('.vals')).toContainText('ν 0,33');
  });

  test('a reload on Simülasyon brings the material back', async ({ page }) => {
    await openTensile(page);
    const vals = await summary(page).locator('.vals').innerText();
    await expect.poll(async () => (await (await page.request.get('/api/settings')).json()).step).toBe('sim');
    const sent = page.waitForResponse((r) => r.url().endsWith('/api/material/fit'), { timeout: 5000 * slow });
    await page.reload();
    await sent;
    await pick(page, 'Çekme numunesi'); // the analysis tab is not remembered
    await expect(summary(page).locator('.vals')).toHaveText(vals, { useInnerText: true });
    await expect(page.getByRole('button', { name: 'Çöz', exact: true })).toBeEnabled();
  });

  test('a record that stops early shows UTS as a lower bound, like Malzeme', async ({ page }) => {
    needRaw();
    const [head, ...rows] = (await readFile(T020(1), 'utf8')).trim().split(/\r?\n/);
    const stress = rows.map((r) => Number(r.split(',')[1]));
    const cut = rows.slice(0, stress.indexOf(Math.max(...stress)) + 1);
    await openMat(page);
    await page.locator('.step input[type=file]').first().setInputFiles({ name: 'kisa.csv', mimeType: 'text/csv', buffer: Buffer.from([head, ...cut].join('\n')) });
    await expect(page.locator('.step .results .row', { hasText: 'UTS' })).toContainText('≥', { timeout: 5000 * slow });
    await goOn(page);
    await expect(summary(page).locator('.vals')).toContainText(/UTS ≥ \d/);
  });
});

test('a value refused in Malzeme is named on Simülasyon, not "load a test"', async ({ page }) => {
  const fix = 'Malzeme adımında düzeltilmesi gereken bir değer var.';
  await openTensile(page);
  await matButton(page).click();
  await openMatRow(page, 'E hesap aralığı');
  await page.getByLabel('E sabit (GPa)').fill('5000');
  await expect(page.locator('.step').getByText(/Sabit E 1 ile 1000 GPa/)).toBeVisible();
  await simButton(page).click();
  await expect(summary(page)).toContainText(fix);
  await expect(page.getByRole('complementary')).toContainText(fix);
  await expect(page.getByText('Önce Malzeme adımında')).toHaveCount(0);
  // a table's E typed in MPa
  await matButton(page).click();
  await closeMatRow(page);
  await page.getByRole('button', { name: 'Boş hâle dön' }).click();
  await page.getByTestId('table-file').setInputFiles(AP50('AP50_malzeme.csv'));
  await page.locator('.step .field', { hasText: 'E (GPa)' }).locator('input').fill('200000');
  await goOn(page);
  const why = 'E 200000 GPa olamaz: 1 ile 1000 GPa arasında olmalı. Değeri GPa olarak yaz, MPa olarak değil.';
  await expect(page.locator('.step').getByRole('alert').filter({ hasText: why })).toBeVisible();
  await simButton(page).click();
  await expect(summary(page)).toContainText(fix);
  await expect(summary(page)).toContainText(why);
  await expect(page.getByRole('button', { name: 'Çöz', exact: true })).toBeDisabled();
});

test.describe('Numune bilgisi and the Workbench table', () => {
  const box = size;
  const solve = (page: Page) => page.getByRole('button', { name: 'Çöz', exact: true });

  test('stress–strain without sizes gives default boxes', async ({ page }) => {
    needRaw();
    await openMat(page);
    await page.locator('.step input[type=file]').first().setInputFiles(T020(1));
    await openMatRow(page, FILE_ROW);
    await expect(page.getByText('İsteğe bağlı. Boş bırakırsan simülasyon varsayılan ölçüleri kullanır.')).toBeVisible();
    await goOn(page);
    await page.getByRole('group', { name: 'Model şekli' }).getByRole('button', { name: 'Yuvarlak' }).click();
    for (const label of ['Ölçü bölgesi çapı D', 'Geçiş yarıçapı R'])
      await expect(box(page, label)).toContainText('varsayılan — testte yok');
    await openRow(page, 'Diğer ölçüler');
    await expect(box(page, 'Ölçü boyu L0')).toContainText('varsayılan — testte yok');
    await toSizes(page);
    await expect(solve(page)).toBeEnabled();
  });

  test('A₀ comes from the sizes, a typed one stays until a size changes; force–extension needs it', async ({ page }) => {
    await openMat(page);
    await page.getByRole('button', { name: 'Örnek veriyle dene' }).click();
    await openMatRow(page, FILE_ROW);
    const a0 = specimenBox(page, 'Kesit A₀');
    const d = specimenBox(page, 'Çap D').locator('input');
    await expect(a0.locator('input')).toHaveValue('78,5');
    await expect(page.getByText('Kuvvet–uzama için A₀ ve L₀ gerekli.')).toBeVisible();
    await d.fill('10');
    await expect(a0.locator('input')).toHaveValue('78,54');
    await expect(a0).toContainText('çaptan, istersen elle yaz');
    await a0.locator('input').fill('80');
    await specimenBox(page, 'Ölçü boyu').locator('input').fill('40');
    await expect(a0.locator('input')).toHaveValue('80');
    await expect(a0).not.toContainText('çaptan');
    await d.fill('12');
    await expect(a0.locator('input')).toHaveValue('113,1');
    await a0.locator('input').fill('');
    await expect(a0.getByRole('alert')).toContainText('A₀ girilmeli');
    await closeMatRow(page);
    await expect(goButton(page)).toBeDisabled();
  });

  test('a hand-typed A₀ invents no D', async ({ page }) => {
    await openTensile(page);
    await matButton(page).click();
    await openMatRow(page, FILE_ROW);
    await specimenBox(page, 'Kesit A₀').locator('input').fill('80');
    await goOn(page);
    await expect(box(page, 'Ölçü bölgesi çapı D')).toContainText('varsayılan — testte yok');
    await openRow(page, 'Diğer ölçüler');
    await expect(box(page, 'Ölçü boyu L0')).toContainText('testten'); // the sample carries L₀
  });

  test('a Workbench table: E is asked for, the summary invents nothing, and it comes back after a reload', async ({ page }) => {
    await openMat(page);
    await page.getByTestId('table-file').setInputFiles(AP50('AP50_malzeme.csv'));
    await expect(page.getByRole('heading', { name: 'Tablodaki değerler' })).toBeVisible();
    const values = page.locator('.step .values');
    await expect(values.locator('.row', { hasText: 'Akma (ilk satır)' })).toContainText('344,7');
    await expect(values.locator('.row', { hasText: 'Satır sayısı' })).toContainText('7');
    await expect(page.locator('.step .plot .scatterlayer .trace')).toHaveCount(1);
    await expect(goButton(page)).toBeDisabled();
    await expect(page.locator('.step').getByText('E değerini gir.')).toBeVisible();
    // Simülasyon gives the same reason, not "load a test"
    await simButton(page).click();
    await pick(page, 'Çekme numunesi');
    await expect(summary(page)).toContainText('E değerini gir.');
    await expect(summary(page)).not.toContainText('Önce Malzeme adımında');
    await expect(page.getByRole('complementary')).toContainText('E değerini gir.');
    await expect(page.getByRole('complementary')).not.toContainText('Önce Malzeme adımında');
    await matButton(page).click();
    await expect(page.getByRole('button', { name: /Workbench CSV indir|APDL/ })).toHaveCount(0);
    await page.locator('.step .field', { hasText: 'E (GPa)' }).locator('input').fill('200');
    await openMatRow(page, FILE_ROW);
    await specimenBox(page, 'Ölçü boyu').locator('input').fill('25');
    await goOn(page);
    const vals = summary(page).locator('.vals');
    await expect(vals).toContainText('Workbench tablosu');
    await expect(vals).toContainText('E 200,0 GPa');
    await expect(summary(page)).not.toContainText(/UTS|Rp|test eğrisi/);
    await openRow(page, 'Diğer ölçüler');
    await expect(box(page, 'Ölçü boyu L0')).toContainText('testten');
    await toSizes(page);
    await expect(solve(page)).toBeEnabled();

    await expect.poll(async () => (await (await page.request.get('/api/settings')).json()).step).toBe('sim');
    await page.reload();
    await pick(page, 'Çekme numunesi');
    await expect(summary(page).locator('.vals')).toContainText('E 200,0 GPa');
    await matButton(page).click();
    await openMatRow(page, FILE_ROW);
    await expect(specimenBox(page, 'Ölçü boyu').locator('input')).toHaveValue('25');
    await closeMatRow(page);
    await page.getByRole('button', { name: 'Boş hâle dön' }).click();
    const recent = page.getByRole('region', { name: 'Son çalışmalar' });
    await expect(recent).toContainText('Workbench tablosu');
    await recent.getByRole('button', { name: /AP50_malzeme/ }).click();
    await expect(page.locator('.step .field', { hasText: 'E (GPa)' }).locator('input')).toHaveValue('200');
  });

  test('Diğer ölçüler opens by itself when it holds a value; a shape change clears the grip size', async ({ page }) => {
    await openMat(page);
    await page.getByRole('button', { name: 'Örnek veriyle dene' }).click();
    await openMatRow(page, FILE_ROW);
    const other = page.getByRole('button', { name: 'Diğer ölçüler (isteğe bağlı)' });
    await other.click();
    await specimenBox(page, 'Tutucu çapı').locator('input').fill('20');
    await specimenBox(page, 'İnce bölge').locator('input').fill('60');
    await expect.poll(async () => page.evaluate(() => localStorage.getItem('materialfit.works'))).toContain('"Lc":60');
    await page.reload();
    await openMatRow(page, FILE_ROW);
    await expect(specimenBox(page, 'İnce bölge').locator('input')).toHaveValue('60');
    await expect(specimenBox(page, 'Tutucu çapı').locator('input')).toHaveValue('20');
    await page.getByRole('group', { name: 'Numune şekli' }).getByRole('button', { name: 'Yassı' }).click();
    await expect(specimenBox(page, 'Tutucu genişliği').locator('input')).toHaveValue('');
  });

  test('clearing the only value in Diğer ölçüler keeps the box being edited', async ({ page }) => {
    await openMat(page);
    await page.getByRole('button', { name: 'Örnek veriyle dene' }).click();
    await openMatRow(page, FILE_ROW);
    await page.getByRole('button', { name: 'Diğer ölçüler (isteğe bağlı)' }).click();
    const lc = specimenBox(page, 'İnce bölge').locator('input');
    await lc.fill('60');
    await expect.poll(async () => page.evaluate(() => localStorage.getItem('materialfit.works'))).toContain('"Lc":60');
    await page.reload();
    await openMatRow(page, FILE_ROW);
    await expect(lc).toHaveValue('60');
    await lc.focus();
    await lc.press('End');
    await lc.press('Backspace');
    await lc.press('Backspace');
    await page.keyboard.type('75');
    await expect(lc).toBeFocused();
    await expect(lc).toHaveValue('75');
  });

  test('after Delikli plaka the hand-off opens Çekme numunesi', async ({ page }) => {
    await openSim(page);
    await tableFromMalzeme(page);
    await expect(analysis(page, 'Çekme numunesi')).toBeVisible();
  });
});
