import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { test, expect, type Page } from '@playwright/test';
import { AP50, analysis, bigChart, closeHistory, FILE_ROW, goOn, matButton, openHistory, openInverse, openMatRow, openResultRow, openRow, openSim, openTensile, pick, simButton, size, sizeBox, specimenBox, tableFromMalzeme, tableRows, toResult, toSizes } from './steps';
import { fresh, slow } from './server';

const MF_FILE = path.resolve(process.cwd(), '../samples/ornek_celik.csv');

fresh('plate sweep solves and draws Kt against Heywood', async ({ page }) => {
  expect((await (await page.request.get('/api/run')).json()).state).toBe('boşta'); // what the server itself says
  await openSim(page);
  await expect(page.getByText('Boşta · çözümde İTÜ VPN gerekir')).toBeVisible();
  await openRow(page, 'Birden çok ölçü dene');
  await page.getByRole('button', { name: 'Delik çapı d', exact: true }).click();
  const boxes = page.locator('.row', { hasText: 'Delik çapı d' }).locator('input');
  await boxes.nth(0).fill('5');
  await boxes.nth(1).fill('25');
  await boxes.nth(2).fill('3');
  await toSizes(page);
  await page.getByRole('button', { name: 'Çöz (3 durum)' }).click();
  await expect(page.getByText('Bitti', { exact: true })).toBeVisible();
  const results = await openResultRow(page, 'Sonuç tablosu');
  await expect(results.locator('tbody tr')).toHaveCount(3);
  await expect(results.locator('tbody .st.ok')).toHaveCount(3);
  await expect(results.locator('tbody tr').first()).toContainText('2 ✓');
  const mesh = await openResultRow(page, 'Ağ');
  await expect(page.getByText('Ağ: Kt,net bütün durumlarda oturdu (en çok 2. adım)')).toBeVisible();
  await mesh.getByRole('combobox', { name: 'Durum' }).selectOption({ label: 'Durum 3 — d=25' });
  await expect(mesh.locator('tbody tr')).toHaveCount(2);
  await expect(mesh.locator('th', { hasText: 'plastik gerinim' })).toHaveCount(0);
  await expect(mesh.getByRole('button', { name: 'Ağı bir adım daha sıklaştır' })).toHaveCount(0);
  await expect((await bigChart(page)).locator('.plot').first().locator('.scatterlayer .trace')).toHaveCount(2);
  await page.keyboard.press('Escape');
  const download = page.waitForEvent('download');
  await page.getByText('Tabloyu indir').click();
  expect((await download).suggestedFilename()).toBe('results.csv');

  // the pictures stand in where the 3D file cannot be read
  await page.route('**/api/run/scene/**', (r) => r.fulfill({ status: 404, json: { error: { message: 'yok', field: 'genel' } } }));
  await page.reload();
  const pics = page.locator('.sim');
  await pics.getByRole('combobox', { name: 'Durum' }).selectOption({ label: 'Durum 3 — d=25' });
  const img = pics.getByRole('img', { name: /von Mises/ });
  await expect(img).toBeVisible();
  await expect.poll(() => img.evaluate((e: HTMLImageElement) => e.naturalWidth)).toBe(1400);
  await expect(img).toHaveAttribute('src', /case_003_vonmises\.png/);
  await pics.getByRole('button', { name: 'Yer değiştirme' }).click();
  await expect(pics.getByRole('img', { name: /Yer değiştirme/ })).toBeVisible();
  await pics.getByRole('img', { name: /Yer değiştirme/ }).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).toHaveCount(0);
});


test('tensile with a test file compares to the test curve', async ({ page }) => {
  await openSim(page);
  await pick(page, 'Çekme numunesi');
  await expect(page.getByRole('button', { name: 'Çöz', exact: true })).toBeDisabled();
  await expect(page.getByRole('button', { name: 'Örnek veri' })).toHaveCount(0);
  await openTensile(page);
  // the sizes are typed once, on the Malzeme step
  await matButton(page).click();
  await openMatRow(page, FILE_ROW);
  await specimenBox(page, 'Çap D').locator('input').fill('10');
  await specimenBox(page, 'Ölçü boyu').locator('input').fill('50');
  await goOn(page);
  const box = (label: string) => size(page, label);
  await expect(box('Ölçü bölgesi çapı D')).toContainText('testten');
  await expect(box('Ölçü bölgesi çapı D').locator('input:not([type=range])')).toHaveValue('10');
  await expect(box('Geçiş yarıçapı R')).toContainText('varsayılan — testte yok');
  await box('Ölçü bölgesi çapı D').locator('input:not([type=range])').fill('10.5');
  await expect(box('Ölçü bölgesi çapı D')).toContainText('elle');
  await box('Ölçü bölgesi çapı D').locator('input:not([type=range])').fill('10');
  await pick(page, 'Delikli plaka');
  await openRow(page, 'Diğer ölçüler');
  await expect(box('Elastisite modülü E')).toContainText('malzemeden');
  await pick(page, 'Çekme numunesi');
  await page.getByRole('button', { name: 'Çöz', exact: true }).click();
  await expect(page.locator('.sim .sum')).toBeVisible(); // its own run is over: "Bitti" may still be that of an earlier one
  await expect(page.getByText('Bitti', { exact: true })).toBeVisible();
  await expect(await tableRows(page)).toHaveCount(1);
  await expect((await bigChart(page)).getByText(/Test eğrisinden en büyük fark/)).toBeVisible();
  await page.keyboard.press('Escape');
  const pics = page.getByRole('group', { name: 'Görüntü türü' });
  for (const name of ['Gerilme', 'Plastik gerinim', 'Yer değiştirme'])
    await expect(pics.getByRole('button', { name })).toBeVisible();
});

test('notched with a Workbench table from Malzeme', async ({ page }) => {
  await openSim(page);
  await pick(page, 'Çentikli çekme');
  await expect(page.getByRole('button', { name: 'Çöz', exact: true })).toBeDisabled();
  await tableFromMalzeme(page);
  await expect(analysis(page, 'Çentikli çekme')).toBeVisible(); // the last used analysis
  await expect(page.locator('.sim .summary')).toContainText('Workbench tablosu');
  await expect(page.locator('.sim .summary')).not.toContainText('UTS');
  await pick(page, 'Çekme numunesi'); // a tensile run in Geçmiş: its result is compared at the end
  await page.getByRole('button', { name: 'Çöz', exact: true }).click();
  await expect(page.locator('.sum .ansys')).toHaveCount(1);
  await pick(page, 'Çentikli çekme');
  await openRow(page, 'Test karşılaştırması');
  await page.locator('.sim input[type=file]').setInputFiles([AP50('AP50_r3.18_test1.csv'), AP50('AP50_r3.18_test2.csv')]);
  await expect(page.getByText('AP50_r3.18_test2.csv')).toBeVisible();
  const card = page.locator('section', { hasText: 'Test karşılaştırması' });
  const typed = (label: string) => card.locator('.field', { hasText: label }).locator('input');
  await typed('Dış çap D').fill('12.7');
  await typed('Çentik dibi çapı d').fill('6.35');
  await typed('Çentik yarıçapı r').fill('3.18');
  await typed('Ekstensometre boyu').fill('25.4');
  await expect(card.getByText(/2 test eğrisi okundu/)).toBeVisible();
  const box = (label: string) => size(page, label);
  await toSizes(page);
  await expect(box('Çentik yarıçapı r')).toContainText('testten');
  await openRow(page, 'Diğer ölçüler');
  await expect(box('Çekme miktarı')).toContainText('testten');
  await expect(box('İnce bölge boyu Lc')).toContainText('varsayılan — testte yok');
  await toSizes(page);
  await page.getByRole('button', { name: 'Çöz', exact: true }).click();
  await expect(page.getByText('Bitti', { exact: true })).toBeVisible();
  const chart = await bigChart(page);
  await expect(chart.locator('.plot').first().locator('.scatterlayer .trace')).toHaveCount(3);
  await expect(chart.getByText(/test ortalamasından/)).toBeVisible();
  await page.keyboard.press('Escape');
  const mesh = await openResultRow(page, 'Ağ');
  await expect(mesh.locator('tbody tr')).toHaveCount(3);
  await expect(mesh.getByText(/Kuvvet 3. ağda oturdu, ama modeldeki/)).toBeVisible();
  await expect(page.getByText('Ağ: Fmax 3. adımda oturdu, yerel değerler henüz oturmadı')).toBeVisible();
  await expect(await tableRows(page)).toContainText('3 ✓');
  await pick(page, 'Çekme numunesi');
  await expect(page.getByRole('button', { name: 'Sonuç ›' })).toHaveCount(0); // the notched run is not the tensile specimen's
  await openInverse(page);
  await expect(page.getByRole('heading', { name: 'Boyun sonrası eğriyi testten bul (ters çözüm)' })).toBeVisible();
  await expect(page.locator('.sim .plot')).toHaveCount(0);
  await toSizes(page);
  // the tensile result itself, opened by a comparison: the notched run is not shown there
  await (await openHistory(page)).filter({ hasText: 'Çekme, yuvarlak' }).first().getByRole('button', { name: 'Karşılaştır' }).click();
  await closeHistory(page);
  const result = page.locator('.sim .sum');
  await expect(result.getByRole('heading', { name: 'Çekme numunesi' })).toBeVisible();
  await expect(result.getByText('Bu numune için henüz sonuç yok; yalnızca karşılaştırılan çalışma görünüyor.')).toBeVisible();
  await expect(result.locator('svg .old')).toHaveCount(1);
  await expect(result.locator('svg .ansys, svg .test, .verdict, .row-link')).toHaveCount(0); // no curve, numbers, table or mesh of the notched run
  await expect((await bigChart(page)).locator('.plot').first().locator('.scatterlayer .trace')).toHaveCount(1); // the compared run alone
});

test('tensile inverse: find the tail after a solve, apply it', async ({ page }) => {
  await openTensile(page);
  const spec = (label: string) => sizeBox(page, label);
  await spec('Ölçü bölgesi çapı D').fill('10');
  await openRow(page, 'Diğer ölçüler');
  await spec('Ölçü boyu L0').fill('50');
  await openInverse(page);
  const card = page.locator('.page section', { hasText: 'Boyun sonrası eğriyi testten bul (ters çözüm)' });
  const find = card.getByRole('button', { name: 'Boyun sonrası eğriyi testten bul' });
  await expect(find).toBeDisabled();
  await expect(card.getByText('Önce Çöz: numune ölçüleri ve ağ oradan alınır.')).toBeVisible();
  await toSizes(page);
  await page.getByRole('button', { name: 'Çöz', exact: true }).click();
  await expect(page.getByText('Bitti', { exact: true })).toBeVisible();
  await openInverse(page);
  await find.click();
  await expect(card.getByText(/denemede uyum sağlandı: tepeden sonra testle ortalama fark/)).toBeVisible({ timeout: 20_000 * slow });
  await expect(card.getByText('Not: Bu özellik henüz gerçek bir çekme testiyle doğrulanmadı. Kullanmadan önce grafiklere bakıp sonucu kendin kontrol et.')).toBeVisible();
  await expect(card.locator('.plot')).toHaveCount(2);
  await expect(card.locator('.plot').nth(1).locator('.scatterlayer .trace')).toHaveCount(3);
  await card.getByRole('button', { name: 'Bu eğriyi kullan' }).click();
  await expect(card.getByText('Bu eğri kullanılıyor')).toBeVisible();
  await toSizes(page);
  await expect(page.getByText(/ters çözüm \(w=0\.\d\d\)/)).toBeVisible();  // the material summary shows the new source
  await openInverse(page);
  const download = page.waitForEvent('download');
  await card.getByText('Eğriyi indir (CSV)').click();
  expect((await download).suggestedFilename()).toBe('ters_cozum_egri.csv');
});

test('Raporu kaydet: Save-as window, Word then PDF', async ({ page }) => {
  // stands in for the system "Save as" window: the user picks the name in `next`, the test reads what was written
  await page.addInitScript(() => {
    const w = window as unknown as Record<string, any>;
    w.__next = 'rapor.docx';
    w.showSaveFilePicker = async (opts: { suggestedName: string }) => ({
      name: w.__next,
      createWritable: async () => ({
        write: async (b: Blob) => {
          const head = Array.from(new Uint8Array(await b.slice(0, 4).arrayBuffer())).map((c) => String.fromCharCode(c)).join('');
          w.__saved = { suggested: opts.suggestedName, head };
        },
        close: async () => {},
      }),
    });
  });
  await openTensile(page);
  const spec = (label: string) => sizeBox(page, label);
  await spec('Ölçü bölgesi çapı D').fill('10');
  await openRow(page, 'Diğer ölçüler');
  await spec('Ölçü boyu L0').fill('50');
  await toSizes(page);
  await page.getByRole('button', { name: 'Çöz', exact: true }).click();
  await expect(page.getByText('Bitti', { exact: true })).toBeVisible();
  const save = page.getByRole('button', { name: 'Raporu kaydet' });
  await save.click();
  const saved = await page.waitForFunction(() => (window as any).__saved);
  const word = (await saved.jsonValue()) as { suggested: string; head: string };
  expect(word.suggested).toMatch(/^simlink_rapor_cekme_\d{8}-\d{6}(-\d+)?\.pdf$/);
  expect(word.head.slice(0, 2)).toBe('PK');
  await expect(page.getByText('✔ Rapor kaydedildi: rapor.docx')).toBeVisible();
  await page.evaluate(() => { const w = window as any; w.__saved = null; w.__next = 'rapor.pdf'; });
  await save.click();
  const pdf = await page.waitForFunction(() => (window as any).__saved, null, { timeout: 60_000 * slow });
  expect(((await pdf.jsonValue()) as { head: string }).head).toBe('%PDF');
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('flat: the test shape moves the model, flat boxes, solve, ters çözüm text', async ({ page }) => {
  await openTensile(page);
  const modelShape = page.getByRole('group', { name: 'Model şekli' });
  const testShape = page.getByRole('group', { name: 'Numune şekli' });
  await matButton(page).click();
  await openMatRow(page, FILE_ROW);
  await testShape.getByRole('button', { name: 'Yassı' }).click();
  await specimenBox(page, 'Genişlik W').locator('input').fill('12.7');
  await specimenBox(page, 'Kalınlık t').locator('input').fill('3.175');
  await specimenBox(page, 'Ölçü boyu').locator('input').fill('50.8');
  await expect(specimenBox(page, 'Kesit A₀').locator('input')).toHaveValue('40,32');
  await goOn(page);
  const box = (label: string) => size(page, label);
  await expect(modelShape.getByRole('button', { name: 'Yassı' })).toHaveClass(/on/);
  await expect(box('Ölçü bölgesi genişliği W').locator('input:not([type=range])')).toHaveValue('12.7');
  await expect(box('Ölçü bölgesi genişliği W')).toContainText('testten');
  await expect(page.getByText(/yassı numunenin 3B sekizde biri/)).toBeVisible();
  // the model alone goes round: the test stays flat, D cannot come from a flat test
  await modelShape.getByRole('button', { name: 'Yuvarlak' }).click();
  await matButton(page).click();
  await openMatRow(page, FILE_ROW);
  await expect(testShape.getByRole('button', { name: 'Yassı' })).toHaveClass(/on/);
  await simButton(page).click();
  await expect(box('Ölçü bölgesi çapı D')).toContainText('varsayılan — test yassı');
  await openRow(page, 'Diğer ölçüler');
  await expect(box('Ölçü boyu L0').locator('input')).toHaveValue('50.8');
  await toSizes(page);
  await modelShape.getByRole('button', { name: 'Yassı' }).click();
  // the tab button stays "on" and reopens flat after a visit elsewhere
  await pick(page, 'Delikli plaka');
  await pick(page, 'Çekme numunesi');
  await expect(box('Kalınlık t').locator('input:not([type=range])')).toHaveValue('3.175');
  await page.getByRole('button', { name: 'Çöz', exact: true }).click();
  await expect(page.getByText('Bitti', { exact: true })).toBeVisible();
  await expect((await bigChart(page)).getByText(/Test eğrisinden en büyük fark/)).toBeVisible();
  await page.keyboard.press('Escape');
  const pics = page.getByRole('group', { name: 'Görüntü türü' });
  await expect(pics.getByRole('button', { name: 'Gerilme' })).toBeVisible();
  await openInverse(page);
  await expect(page.getByText(/Yassı numunede/)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Boyun sonrası eğriyi testten bul' })).toBeEnabled();
});

test('mesh: a local value not settled, refine one more mesh', async ({ page }) => {
  await openTensile(page);
  const spec = (label: string) => sizeBox(page, label);
  await spec('Ölçü bölgesi çapı D').fill('10');
  await openRow(page, 'Diğer ölçüler');
  await spec('Ölçü boyu L0').fill('50');
  await toSizes(page);
  await page.getByRole('button', { name: 'Çöz', exact: true }).click();
  await expect(page.getByText('Bitti', { exact: true })).toBeVisible();
  const mesh = await openResultRow(page, 'Ağ');
  const refine = mesh.getByRole('button', { name: 'Ağı bir adım daha sıklaştır' });
  await expect(mesh.locator('th', { hasText: 'en büyük eşdeğer plastik gerinim' })).toBeVisible();
  await expect(mesh.locator('tbody tr')).toHaveCount(3);
  await expect(mesh.getByText(/hâlâ değişiyor \(sınır %2\)/)).toBeVisible();
  await expect(mesh.getByText('4. ağ · tahmini', { exact: false })).toBeVisible();
  await expect(mesh.getByText(/en fazla/)).toHaveCount(0);
  await expect(mesh.getByText(/Richardson/)).toBeVisible();
  await refine.click();
  await expect(page.getByText('Bitti', { exact: true })).toBeVisible();
  await expect(mesh.locator('tbody tr')).toHaveCount(4);
  await refine.click();
  await expect(mesh.locator('tbody tr')).toHaveCount(5);
  await expect(mesh.getByText('✔ 5. ağda hepsi oturdu (sınır %2). Grafik, tablo ve görüntüler bu ağdan.')).toBeVisible();
  await expect(refine).toHaveCount(0);
  await expect((await tableRows(page)).first()).toContainText('5');
});

test('notched sweep: notch root sizes, one curve each, peak force chart, no inverse', async ({ page }) => {
  await openSim(page);
  await pick(page, 'Çentikli çekme');
  await tableFromMalzeme(page);
  const files = page.locator('.sim input[type=file]');
  await openRow(page, 'Test karşılaştırması');
  await files.setInputFiles([AP50('AP50_r3.18_test1.csv'), AP50('AP50_r3.18_test2.csv')]);
  const card = page.locator('section', { hasText: 'Test karşılaştırması' });
  const typed = (label: string) => card.locator('.field', { hasText: label }).locator('input');
  await typed('Dış çap D').fill('12.7');
  await typed('Çentik dibi çapı d').fill('6.35');
  await typed('Çentik yarıçapı r').fill('3.18');
  await typed('Ekstensometre boyu').fill('25.4');
  await expect(card.getByText(/2 test eğrisi okundu/)).toBeVisible();
  await openRow(page, 'Birden çok ölçü dene');
  const sweep = page.locator('section', { hasText: 'Birden çok ölçü dene' });
  await sweep.getByRole('button', { name: 'Çentik dibi çapı d' }).click();
  const boxes = sweep.locator('.row').locator('input');
  await boxes.nth(0).fill('5.35');
  await boxes.nth(1).fill('7.35');
  await boxes.nth(2).fill('3');
  await expect(sweep.getByText('tahmini süre 3–6 dk')).toBeVisible();
  await toSizes(page);
  await page.getByRole('button', { name: 'Çöz (3 durum)' }).click();
  await expect(page.getByText('Bitti', { exact: true })).toBeVisible();
  await expect(await tableRows(page)).toHaveCount(3);
  const chart = await bigChart(page);
  await expect(chart.locator('.plot').first().locator('.scatterlayer .trace')).toHaveCount(5); // 2 tests + 3 cases
  await expect(chart.getByText('Tepe kuvveti – Çentik dibi çapı d')).toBeVisible();
  // an open chart takes the colours of the other theme
  const curves = () => chart.locator('.plot').first().locator('.scatterlayer .trace path.js-line')
    .evaluateAll((all) => all.map((e) => getComputedStyle(e).stroke));
  const before = await curves();
  expect(new Set(before).size).toBe(5);
  const theme = page.locator('html');
  const was = await theme.getAttribute('data-theme');
  const other = () => page.evaluate(() => document.querySelector<HTMLElement>('[aria-label*="temaya geç"]')!.click()); // it is behind the dialog
  await other();
  await expect(theme).not.toHaveAttribute('data-theme', was ?? '');
  await expect.poll(async () => (await curves()).filter((c) => before.includes(c))).toEqual([]);
  expect(new Set(await curves()).size).toBe(5);
  await other();
  await expect.poll(curves).toEqual(before);
  await expect(chart.getByText(/^Durum 2 \(tarama öncesi ölçüler\): ANSYS tepe kuvveti/)).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.locator('.sum .row-link').first()).toBeVisible();
  await expect(page.locator('.sim .row-link', { hasText: 'Ters çözüm' })).toHaveCount(0);
  await toSizes(page);
  await expect(page.locator('.sim .row-link').first()).toBeVisible();
  await expect(page.locator('.row-link', { hasText: 'Ters çözüm' })).toHaveCount(0);
});

test('round tensile sweep: every case drawn, inverse asks for a single case', async ({ page }) => {
  await openTensile(page);
  const spec = (label: string) => sizeBox(page, label);
  await spec('Ölçü bölgesi çapı D').fill('10');
  await openRow(page, 'Diğer ölçüler');
  await spec('Ölçü boyu L0').fill('50');
  await toSizes(page);
  await openRow(page, 'Birden çok ölçü dene');
  const sweep = page.locator('section', { hasText: 'Birden çok ölçü dene' });
  await sweep.getByRole('button', { name: 'Geçiş yarıçapı R' }).click();
  const boxes = sweep.locator('.row').locator('input');
  await boxes.nth(0).fill('5');
  await boxes.nth(1).fill('15');
  await boxes.nth(2).fill('2');
  await toSizes(page);
  await page.getByRole('button', { name: 'Çöz (2 durum)' }).click();
  await expect(page.getByText('Bitti', { exact: true })).toBeVisible();
  const chart = await bigChart(page);
  await expect(chart.locator('.plot').first().locator('.scatterlayer .trace')).toHaveCount(3); // test + 2 cases
  await page.keyboard.press('Escape');
  await openInverse(page);
  await expect(page.getByText('Ters çözüm için tarama olmadan tek durum çöz.')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Boyun sonrası eğriyi testten bul' })).toBeDisabled();
});

test('history: open an older run, go back, compare a run as a grey curve', async ({ page }) => {
  await openSim(page);
  const solve = async (d: string) => {
    await toSizes(page);
    await sizeBox(page, 'Delik çapı d').fill(d);
    await page.getByRole('button', { name: /^Çöz/ }).click();
    await expect(page.getByText('Bitti', { exact: true })).toBeVisible();
  };
  await solve('7');
  await solve('9');
  const rows = await openHistory(page);
  await expect(rows.first()).toContainText('şu an açık');
  await expect(rows.first()).toContainText('Delikli plaka');
  await expect(rows.first()).toContainText(/Kt \d/);
  await rows.nth(1).getByRole('button', { name: 'Aç' }).click();
  await expect(page.getByText(/^Eski çalışma açık: /)).toBeVisible();
  await openHistory(page);
  await expect(rows.nth(1)).toContainText('şu an açık');
  await toSizes(page);
  await expect(sizeBox(page, 'Delik çapı d')).toHaveValue('7');
  await page.getByRole('button', { name: 'Son çözüme dön' }).click();
  await expect(page.getByText(/^Eski çalışma açık: /)).toHaveCount(0);
  await openHistory(page);
  await expect(rows.first()).toContainText('şu an açık');
  await rows.nth(1).getByRole('button', { name: 'Karşılaştır' }).click();
  await expect(page.locator('.sum').getByText(/Gri noktalı çizgi: karşılaştırılan çalışma/)).toBeVisible(); // beside the small curve too
  await expect(page.locator('.sum svg .old-case')).toHaveCount(1);
  await expect(page.locator('.sum svg .old-case')).toBeVisible();
  const chart = await bigChart(page);
  await expect(chart.getByText(/Gri noktalı çizgi: karşılaştırılan çalışma/)).toBeVisible();
  await expect(chart.locator('.plot').first().locator('.scatterlayer .trace')).toHaveCount(3); // grey + Heywood + ANSYS
  await chart.getByRole('button', { name: 'Kaldır' }).click();
  await expect(chart.locator('.plot').first().locator('.scatterlayer .trace')).toHaveCount(2);
  await page.keyboard.press('Escape');
  await pick(page, 'Çekme numunesi');
  await openHistory(page);
  await expect(rows.nth(1)).toBeVisible();
  await expect(rows.nth(1).getByRole('button', { name: 'Karşılaştır' })).toHaveCount(0); // only same template
});

test('fracture: find the limit from the tests, use it on another notch', async ({ page }) => {
  await openSim(page);
  await pick(page, 'Çentikli çekme');
  const card = page.locator('section', { has: page.getByRole('heading', { name: 'Çatlak başlangıcı', exact: true }) });
  await openRow(page, 'Çatlak başlangıcı');
  await expect(card.getByRole('button', { name: 'Kapalı' })).toHaveAttribute('aria-pressed', 'true');
  await tableFromMalzeme(page);
  const files = page.locator('.sim input[type=file]');
  await openRow(page, 'Çatlak başlangıcı');
  await card.getByRole('button', { name: 'Testten bul' }).click();
  await toSizes(page);
  await page.getByRole('button', { name: /^Çöz/ }).click();
  const missing = page.getByText(/kopmaya kadar giden bir test eğrisi gerekli: Test karşılaştırması satırından yükle/);
  await expect(missing).toBeVisible();
  const row = page.locator('.row-link', { hasText: 'Çatlak başlangıcı' });
  await expect(row).toContainText('hatalı');
  await openRow(page, 'Çatlak başlangıcı'); // the reason is on its page too, and goes with the setting
  await expect(card.getByRole('alert')).toContainText('kopmaya kadar giden bir test eğrisi gerekli');
  await card.getByRole('button', { name: 'Kapalı' }).click();
  await expect(card.getByRole('alert')).toHaveCount(0);
  await card.getByRole('button', { name: 'Testten bul' }).click();
  await toSizes(page);
  await expect(row).toContainText('testten bulunacak');
  await expect(missing).toHaveCount(0);
  await page.getByRole('button', { name: /^Çöz/ }).click();
  await expect(missing).toBeVisible();
  await openRow(page, 'Test karşılaştırması');
  await files.setInputFiles([AP50('AP50_r3.18_test1.csv'), AP50('AP50_r3.18_test2.csv')]);
  await expect(page.getByText(/2 test eğrisi okundu/)).toBeVisible();
  await toSizes(page);
  await expect(row).toContainText('testten bulunacak'); // the test is there now
  await page.getByRole('button', { name: /^Çöz/ }).click();
  await expect(page.locator('.sim .sum')).toBeVisible(); // the run is over
  await openResultRow(page, 'Çatlak başlangıcı');
  await expect(card.getByText(/Testten tahmin edilen sınır/)).toBeVisible();
  await card.getByRole('button', { name: 'Bu değeri kullan' }).click();
  await expect(card.getByRole('status')).toContainText(/Şimdi kullanılan sınır: εf = 0[.]\d+/);
  await toSizes(page);
  await sizeBox(page, 'Çentik yarıçapı r').fill('2');
  await page.getByRole('button', { name: /^Çöz/ }).click();
  await expect(page.locator('.sim .sum')).toBeVisible(); // the run is over
  await openResultRow(page, 'Çatlak başlangıcı');
  await expect(card.getByText(/Çatlak başlangıcı:/)).toBeVisible();
  const chart = await bigChart(page);
  await expect(chart.getByText('ANSYS çatlak başlangıcı')).toBeVisible();
  await expect(chart.getByText('testte tahmini kopma')).toBeVisible();
});

/** Turkish still on screen: Turkish letters, or a text node that is a Turkish key of the catalogue. */
async function turkish(page: Page): Promise<string[]> {
  const keys = Object.values(JSON.parse(await readFile('../i18n/en.json', 'utf8')) as Record<string, Record<string, string>>)
    .flatMap((s) => Object.entries(s)).filter(([tr, en]) => tr !== en).map(([tr]) => tr);
  return page.evaluate((keys) => {
    const known = new Set(keys), out: string[] = [];
    const bad = (s: string) => known.has(s) || /[çğıöşüÇĞİÖŞÜ]/.test(s.replace('İTÜ VPN', ''));
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let n; (n = w.nextNode());) {
      const s = (n.textContent ?? '').trim();
      const option = n.parentElement?.closest('option');
      if (option && option.value === s) continue; // a column name of the user's own file
      if (n.parentElement?.closest('.tip-bubble:not(.on)')) continue; // a tip that has closed keeps its last text, unseen
      if (s && n.parentElement?.closest('script, style') === null && bad(s)) out.push(s);
    }
    for (const e of document.querySelectorAll('[title],[aria-label],[placeholder],[alt]')) {
      if (e.closest('.lang')) continue; // "Türkçe" on the switch itself
      for (const a of ['title', 'aria-label', 'placeholder', 'alt']) if (bad(e.getAttribute(a) ?? '')) out.push(`${a}: ${e.getAttribute(a)}`);
    }
    return out;
  }, keys);
}
const language = (page: Page, name: 'TR' | 'EN') => page.getByRole('button', { name, exact: true }).click();
const boxValues = (page: Page) => page.evaluate(() =>
  [...document.querySelectorAll<HTMLInputElement>('.sim input:not([type=file]), .sim select')].map((e) => e.value));
const cells = async (page: Page, title: string) => (await openResultRow(page, title)).locator('tbody td.mono, tbody .mono').allTextContents();

test.describe('language', () => {
  test.afterEach(async ({ request }) => { await request.put('/api/settings', { data: { lang: 'tr' } }); });

  test('tensile: switching keeps inputs, results and the inverse solution; kept after a reload', async ({ page }) => {
    const errors: string[] = [];
    page.on('pageerror', (e) => errors.push(e.message));
    await openTensile(page);
    const spec = (label: string) => sizeBox(page, label);
    await spec('Ölçü bölgesi çapı D').fill('10');
    await openRow(page, 'Diğer ölçüler');
  await spec('Ölçü boyu L0').fill('50');
  await toSizes(page);
    await page.getByRole('button', { name: 'Çöz', exact: true }).click();
    await expect(page.getByText('Bitti', { exact: true })).toBeVisible();
    await openInverse(page);
    await page.getByRole('button', { name: 'Boyun sonrası eğriyi testten bul' }).click();
    await expect(page.getByText(/denemede uyum sağlandı: tepeden sonra/)).toBeVisible({ timeout: 20_000 * slow });
    await openHistory(page);
    await expect(page.getByRole('heading', { name: 'Geçmiş', exact: true })).toBeVisible();
    const solves: string[] = [];
    page.on('request', (r) => { if (r.method() === 'POST') solves.push(r.url()); });
    const allBoxes = async (other: string) => { // on the sizes, then behind the row
      await toSizes(page);
      const main = await boxValues(page);
      await openRow(page, other);
      return [...main, ...await boxValues(page)];
    };
    const boxes = await allBoxes('Diğer ölçüler');
    expect(boxes.length).toBeGreaterThan(8);
    /** how many lines the full chart and the charts of the ters çözüm have; ends on the result */
    const traces = async (inverse: string) => {
      const page1 = await openResultRow(page, inverse);
      await expect(page1.locator('.plot .main-svg').last()).toBeVisible();
      if (inverse !== 'Ters çözüm') expect(await turkish(page)).toEqual([]);
      const n = await page.locator('.scatterlayer .trace').count();
      const chart = await bigChart(page);
      if (inverse !== 'Ters çözüm') {
        await expect(chart.locator('.plot').first()).toContainText('Engineering stress [MPa]');
        expect(await turkish(page)).toEqual([]);
      }
      const all = n + await page.locator('.scatterlayer .trace').count();
      await page.keyboard.press('Escape');
      await expect(chart).toHaveCount(0);
      return all;
    };
    await toResult(page);
    const before = { boxes, onResult: await boxValues(page), results: await cells(page, 'Sonuç tablosu'), traces: await traces('Ters çözüm') };
    expect(before.traces).toBeGreaterThan(6);

    await openHistory(page);
    await language(page, 'EN');
    await expect(page.getByText('Finished', { exact: true })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Run history' })).toBeVisible();
    expect(await turkish(page)).toEqual([]);
    expect(await boxValues(page)).toEqual(before.onResult);
    expect(await cells(page, 'Results table')).toEqual(before.results);
    expect(await turkish(page)).toEqual([]);
    expect(await traces('Inverse analysis')).toBe(before.traces);
    for (const row of ['Mesh', 'Crack initiation']) {
      await openResultRow(page, row);
      expect(await turkish(page)).toEqual([]);
    }
    expect(await allBoxes('Other dimensions')).toEqual(before.boxes);
    expect(await turkish(page)).toEqual([]);
    await toSizes(page);
    expect(await turkish(page)).toEqual([]);
    expect(solves).toEqual([]); // nothing was solved or calculated again

    // the ANSYS pictures are asked for in the language of the screen
    await page.route('**/api/run/scene/**', (r) => r.abort());
    await page.reload();
    await expect(page.locator('.sum .row-link').first()).toBeVisible(); // the finished run
    await expect(page.getByRole('img', { name: /von Mises/ })).toHaveAttribute('src', /lang=en/);
    expect(await turkish(page)).toEqual([]);
    await toSizes(page);
    await expect(page.getByRole('button', { name: 'Solve', exact: true })).toBeVisible();
    await expect(page.getByRole('button', { name: 'EN', exact: true })).toHaveAttribute('aria-pressed', 'true');
    await language(page, 'TR');
    await expect(page.getByRole('button', { name: 'Çöz', exact: true })).toBeVisible();
    expect(errors).toEqual([]);
  });

  test('plate, flat and notched in English: no Turkish left, fracture limit found', async ({ page }) => {
    await openSim(page);
    await language(page, 'EN');
    await expect(analysis(page, 'Plate with a hole')).toBeVisible();
    expect(await turkish(page)).toEqual([]);
    await page.getByRole('button', { name: 'Choose specimen' }).click();
    await expect(page.getByRole('button', { name: 'Notched tensile specimen' })).toBeVisible();
    expect(await turkish(page)).toEqual([]);
    await pick(page, 'Tensile specimen');
    await page.getByRole('group', { name: 'Model shape' }).getByRole('button', { name: 'Flat' }).click();
    await expect(page.getByText(/eighth/).first()).toBeVisible();
    expect(await turkish(page)).toEqual([]);

    await pick(page, 'Notched tensile specimen');
    await tableFromMalzeme(page);
    await matButton(page).click();
    await expect(page.getByRole('heading', { name: 'Values in the table' })).toBeVisible();
    await expect(page.locator('.step .plot')).toContainText('True stress, MPa');
    expect(await turkish(page)).toEqual([]);
    await simButton(page).click();
    const files = page.locator('.sim input[type=file]');
    for (const row of ['Other dimensions', 'Try several sizes', 'Test comparison', 'Crack initiation']) {
      await openRow(page, row);
      expect(await turkish(page)).toEqual([]);
    }
    await page.getByRole('button', { name: 'Determine from test' }).click();
    await toSizes(page);
    await page.getByRole('button', { name: /^Solve/ }).click();
    await expect(page.locator('.error, .msg.err, [role=alert]').first()).toBeVisible();
    expect(await turkish(page)).toEqual([]);
    await openRow(page, 'Test comparison');
    await files.setInputFiles([AP50('AP50_r3.18_test1.csv'), AP50('AP50_r3.18_test2.csv')]);
    await expect(page.getByText(/2 test curve/)).toBeVisible();
    expect(await turkish(page)).toEqual([]);
    await toSizes(page);
    await page.getByRole('button', { name: /^Solve/ }).click();
    await expect(page.locator('.sim .sum')).toBeVisible(); // the run is over
    await expect(page.locator('.sum .verdict')).toContainText('Peak force');
    expect(await turkish(page)).toEqual([]);
    const chart = await bigChart(page);
    await expect(chart.locator('.plot').first()).toContainText('Force [kN]');
    expect(await turkish(page)).toEqual([]);
    await page.keyboard.press('Escape');
    for (const row of ['Mesh', 'Results table']) {
      await openResultRow(page, row);
      expect(await turkish(page)).toEqual([]);
    }
    await openResultRow(page, 'Crack initiation');
    await expect(page.getByText(/εf = /).first()).toBeVisible();
    await expect(page.getByText('Finished', { exact: true })).toBeVisible();
    expect(await turkish(page)).toEqual([]);
  });
});
