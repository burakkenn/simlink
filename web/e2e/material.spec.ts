import { test, expect } from '@playwright/test';
import { readFile } from 'node:fs/promises';
import { closeMatRow, FILE_ROW, openMat, openMatRow } from './steps';
import { PORT, slow } from './server';

// MaterialFit's old e2e tests; they run against the merged app once the Malzeme step is shown.
const ORIGIN = `http://127.0.0.1:${PORT}`;

// a test that stops halfway must not leave English to the ones after it: the server keeps the language
test.afterEach(async ({ request }) => { await request.put('/api/settings', { data: { lang: 'tr' } }); });

test('smoke: sample → results → export → theme', async ({ page }) => {
  const requests: string[] = [];
  const errors: string[] = [];
  page.on('request', (r) => requests.push(r.url()));
  page.on('console', (m) => { if (m.type() === 'error') errors.push(`console: ${m.text()}`); });
  page.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`));

  // stands in for the system "Save as" window: records the suggested name and what gets written
  await page.addInitScript(() => {
    const w = window as unknown as Record<string, unknown>;
    w.showSaveFilePicker = async (opts: { suggestedName: string }) => ({
      createWritable: async () => ({
        write: async (b: Blob) => { w.__saved = { name: opts.suggestedName, text: await b.text() }; },
        close: async () => {},
      }),
    });
  });
  await openMat(page);
  await expect(page.getByText('Çekme testi dosyanı buraya bırak')).toBeVisible();

  await page.getByRole('button', { name: 'Örnek veriyle dene' }).click();
  await expect(page.getByText('GPa').first()).toBeVisible({ timeout: 3000 * slow });
  // one specimen: E and Rp0.2 carry a small "± …" (E window shifted a little)
  await expect(page.locator('.results .pm')).toHaveCount(2);

  await page.getByRole('tab', { name: 'Boyun sonrası (tahmin)' }).click();
  await expect(page.getByLabel('α (Swift payı)')).toBeVisible();

  await openMatRow(page, 'Workbench tablosu');
  await page.getByRole('button', { name: /Workbench CSV indir/ }).click();
  const saved = await page.waitForFunction(() => (window as unknown as { __saved?: unknown }).__saved);
  const { name, text } = (await saved.jsonValue()) as { name: string; text: string };
  expect(name).toBe('ornek_celik_ansys.csv');
  expect(text.replace(/^\uFEFF/, '').split(/\r?\n/)[0]).toBe('Plastic Strain [-],Stress [MPa]');

  await openMatRow(page, 'Bütün sonuçlar');
  await page.getByRole('button', { name: /Sonu\u00E7 \u00F6zetini kaydet/ }).click();
  const summary = await page.waitForFunction(
    () => ((window as unknown as { __saved?: { name: string } }).__saved?.name.endsWith('.xlsx') ? true : null));
  expect(await summary.jsonValue()).toBe(true);
  const xlsx = await page.evaluate(() => (window as unknown as { __saved: { name: string; text: string } }).__saved);
  expect(xlsx.name).toBe('ornek_celik_ozet.xlsx');
  expect(xlsx.text.startsWith('PK')).toBe(true); // an xlsx file is a zip archive

  await closeMatRow(page);
  await page.getByRole('button', { name: 'Koyu temaya geç' }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await page.getByLabel('Çalışma adı').fill('Deneme çeliği');
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  // the open work comes back by itself after a reload, name included
  await expect(page.getByLabel('Çalışma adı')).toHaveValue('Deneme çeliği', { timeout: 3000 * slow });
  await expect(page.getByText('GPa').first()).toBeVisible();
  await page.getByRole('button', { name: 'Boş hâle dön' }).click();
  await expect(page.getByRole('region', { name: 'Son çalışmalar' })).toContainText('Deneme çeliği');

  expect(errors).toEqual([]);
  const outside = requests.filter(
    (u) => !(u.startsWith(ORIGIN) || u.startsWith('data:') || u.startsWith('blob:')),
  );
  expect(outside).toEqual([]);
});

test('several specimens: average → one specimen → back', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  const [head, ...rows] = (await readFile('../samples/ornek_celik.csv', 'utf8')).trim().split(/\r?\n/);
  const sep = head.includes(';') ? ';' : ',';
  const forceCol = head.split(sep).findIndex((h) => /kuvvet|force/i.test(h));
  const files = [1, 1.03, 0.96].map((k, i) => ({
    name: `deney${i + 1}.csv`, mimeType: 'text/csv',
    buffer: Buffer.from([head, ...rows.map((r) => r.split(sep)
      .map((v, c) => (c === forceCol ? String(Number(v.replace(',', '.')) * k) : v)).join(sep))].join('\n')),
  }));

  await openMat(page);
  await page.locator('input[type=file]').first().setInputFiles(files);
  await openMatRow(page, FILE_ROW);
  // Force data needs A₀ and L₀; typed once on the average screen, they apply to all three.
  await page.getByLabel('A₀ (mm²)').fill('78.5');
  await page.getByLabel('L₀ (mm)').fill('50');
  await closeMatRow(page);
  await expect(page.getByText('Ortalama (3 numune)')).toBeVisible();
  await expect(page.locator('.results')).toContainText('±');
  await page.screenshot({ path: 'test-results/ortalama.png' });

  await expect(page.locator('.step .row-link', { hasText: 'Numuneler' })).toContainText('3 test');
  await openMatRow(page, 'Numuneler');
  await page.getByRole('button', { name: /deney2\.csv/ }).click();
  await closeMatRow(page);
  await expect(page.getByRole('heading', { name: 'Sonuçlar' })).toBeVisible();
  // its own small "± …" (E window) is there; no value carries the spread of the average
  await expect(page.locator('.results .pm')).toHaveCount(2);
  const own = await page.locator('.results .val').evaluateAll((all) => all.map((v) => [...v.childNodes].filter((n) => !(n as HTMLElement).classList?.contains('pm')).map((n) => n.textContent).join('')));
  expect(own).toHaveLength(4);
  expect(own.join(' ')).not.toContain('±');
  await page.screenshot({ path: 'test-results/numune.png' });

  await openMatRow(page, 'Numuneler');
  await page.getByRole('button', { name: 'Ortalama', exact: true }).click();
  await page.getByRole('button', { name: 'Numune ekle' }).click({ trial: true });
  await page.locator('input[type=file]').nth(1).setInputFiles([{ ...files[0], name: 'deney4.csv' }]);
  await closeMatRow(page);
  await expect(page.getByText('Ortalama (4 numune)')).toBeVisible();
  await expect(page.getByText('±1 std. sapma')).toBeVisible();
  await openMatRow(page, 'Numuneler');
  await page.getByLabel('deney3.csv ortalamaya dahil').uncheck();
  await closeMatRow(page);
  await expect(page.getByText('Ortalama (3 numune)')).toBeVisible();
  await openMatRow(page, 'Workbench tablosu');
  // a browser without the "Save as" window: plain download with the suggested name
  await page.evaluate(() => { delete (window as unknown as Record<string, unknown>).showSaveFilePicker; });
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('button', { name: /Workbench CSV indir/ }).click(),
  ]);
  expect(download.suggestedFilename()).toBe('deney1_ortalama_3_numune_ansys.csv');
  expect((await readFile(await download.path(), 'utf8')).split(/\r?\n/).length).toBeGreaterThan(10);
  expect(errors).toEqual([]);
});

test('machine export: kN + extensometer taken off → continued with the crosshead', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  const [head, ...rows] = (await readFile('../samples/ornek_celik.csv', 'utf8')).trim().split(/\r?\n/);
  const sep = head.includes(';') ? ';' : ',';
  const cols = head.split(sep);
  const fi = cols.findIndex((h) => /kuvvet|force/i.test(h));
  const ei = cols.findIndex((h) => /uzama|ext/i.test(h));
  const num = (v: string) => Number(v.replace(',', '.'));
  const lines = rows.map((r) => {
    const v = r.split(sep);
    const ext = num(v[ei]);
    const keep = ext < 1.5; // extensometer off at 1.5 mm (3 % over L0 = 50)
    return [keep ? String(ext) : '', String(num(v[fi]) / 1000), String(ext * 1.4 + 0.3)].join(';');
  });
  const file = { name: 'makine.csv', mimeType: 'text/csv',
    buffer: Buffer.from(['Extensometer (mm);Load (kN);Crosshead (mm)', ...lines].join('\n')) };

  await openMat(page);
  await page.locator('input[type=file]').first().setInputFiles(file);
  await openMatRow(page, FILE_ROW);
  await page.getByRole('button', { name: 'Kuvvet–Uzama' }).click();
  await page.getByLabel('A₀ (mm²)').fill('78.5');
  await page.getByLabel('L₀ (mm)').fill('50');
  await expect(page.getByLabel('Devam sütunu')).toHaveValue('Crosshead (mm)');
  await expect(page.getByText(/sürdürüldü/)).toBeVisible({ timeout: 3000 * slow });
  await expect(page.getByText(/kN olarak okundu/)).toBeVisible();
  await page.getByLabel('Devam sütunu').selectOption('');
  await expect(page.getByText(/sonrası kullanılmadı/)).toBeVisible({ timeout: 3000 * slow });
  expect(errors).toEqual([]);
});

test('language: instant, remembered, and nothing the user did is lost', async ({ page }) => {
  const errors: string[] = [];
  const analyses: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('request', (r) => { if (/api\/mat\/(analyze|average)$/.test(r.url())) analyses.push(r.url()); });
  const keys = Object.values(JSON.parse(await readFile('../i18n/en.json', 'utf8')) as Record<string, Record<string, string>>)
    .flatMap((s) => Object.entries(s)).filter(([tr, en]) => tr !== en).map(([tr]) => tr);
  /** Turkish still on screen: Turkish letters, or a text node that is a Turkish key of the catalogue. */
  const turkish = () => page.evaluate((keys) => {
    const known = new Set(keys), out: string[] = [];
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let n; (n = w.nextNode());) {
      const s = (n.textContent ?? '').trim();
      if (s && n.parentElement?.closest('option, script, style, .name, .tip-bubble:not(.on)') === null && (known.has(s) || /[çğıöşüÇĞİÖŞÜ]/.test(s.replace('İTÜ VPN', '')))) out.push(s); // the hidden Simülasyon screen names the VPN in English too
    }
    for (const e of document.querySelectorAll('[title],[aria-label],[aria-description],[placeholder]')) {
      for (const a of ['title', 'aria-label', 'aria-description', 'placeholder']) {
        const s = e.getAttribute(a) ?? '';
        if (e.closest('.lang') === null && (known.has(s) || /[çğıöşüÇĞİÖŞÜ]/.test(s.replace('İTÜ VPN', '')))) out.push(`${a}: ${s}`);
      }
    }
    return out;
  }, keys);

  await openMat(page);
  await page.getByRole('button', { name: 'EN', exact: true }).click();
  await expect(page.getByText('Drop your tensile test file here')).toBeVisible();
  expect(await turkish()).toEqual([]);
  await page.getByRole('button', { name: 'TR', exact: true }).click();
  await page.getByRole('button', { name: 'Örnek veriyle dene' }).click();
  await expect(page.locator('.results .pm')).toHaveCount(2);

  await page.getByLabel('Çalışma adı').fill('B1');
  await page.getByLabel('Çalışma adı').hover();
  await expect(page.locator('.tip-bubble')).toHaveClass(/on/); // once closed, a bubble keeps its last words unseen
  await openMatRow(page, FILE_ROW);
  await page.getByLabel('Z (%)').fill('40');
  await openMatRow(page, 'E hesap aralığı');
  await page.getByLabel('Başlangıç (MPa)').fill('50');
  await page.getByLabel('Başlangıç (MPa)').press('Enter');
  await expect(page.locator('.step .pane')).not.toHaveClass(/waiting/, { timeout: 3000 * slow });
  /** all of them; the sign of a percentage changes its side with the language */
  const values = async (row: string) => (await (await openMatRow(page, row)).locator('.results .val').allTextContents())
    .map((v) => v.replace(/^(.*?)%(.*)$/, '$1$2%'));
  /** the name, then the boxes of the two rows that have some */
  const inputs = async (...rows: string[]) => {
    const all = [await page.getByLabel(/^(Çalışma adı|Analysis name)$/).inputValue()];
    for (const row of rows) all.push(...await (await openMatRow(page, row)).locator('input, select').evaluateAll((e) => e.map((x) => (x as HTMLInputElement).value)));
    await closeMatRow(page);
    return all;
  };
  const tr = [FILE_ROW, 'E hesap aralığı'], en = ['File and specimen details', 'Elastic fit range'];
  const range = () => page.evaluate(() => JSON.stringify((document.querySelector('.plot') as any)._fullLayout.xaxis.range));
  await page.waitForTimeout(600); // the curve animation of the new E range ends
  // zoom in: a language change must not throw the zoom away either
  const box = (await page.locator('.step .plot').boundingBox())!;
  await page.mouse.move(box.x + box.width * 0.2, box.y + box.height * 0.2);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.5, box.y + box.height * 0.5, { steps: 5 });
  await page.mouse.up();
  await expect(page.getByRole('button', { name: 'Geri al' })).toBeEnabled();
  await closeMatRow(page);
  const before = { inputs: await inputs(...tr), values: await values('Bütün sonuçlar'), range: await range(), runs: analyses.length };
  expect(before.values).toHaveLength(6);
  expect(before.inputs.length).toBeGreaterThan(8);
  await closeMatRow(page);
  expect(before.runs).toBeGreaterThan(0); // the pattern does see the calculations

  await page.getByRole('button', { name: 'EN', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Results' })).toBeVisible();
  await expect(page.locator('.step .plot')).toContainText('Engineering strain, %');
  await expect(page.locator('.step .plot')).not.toContainText('uzama');
  expect((await values('All results')).map((v) => v.replaceAll('.', ','))).toEqual(before.values.map((v) => v.replaceAll('.', ',')));
  await closeMatRow(page);
  const now = await inputs(...en);
  expect(now).toContain('0.3'); // ν: the decimal mark follows the language, the value stays
  expect(now.map((v) => v.replace('.', ','))).toEqual(before.inputs.map((v) => v.replace('.', ',')));
  expect(await range()).toBe(before.range);
  await expect(page.getByRole('button', { name: 'Undo' })).toBeEnabled();
  expect(analyses.length).toBe(before.runs); // nothing was recalculated
  expect(await turkish()).toEqual([]);

  for (const row of [...en, 'Specimens', 'All results', 'Workbench table']) {
    await openMatRow(page, row);
    expect(await turkish()).toEqual([]);
  }
  await page.getByRole('button', { name: 'Show table' }).click();
  for (const tab of [/True/, /Post-necking/]) {
    await page.getByRole('tab', { name: tab }).click();
    await expect(page.locator('.step .plot')).toContainText('True plastic strain');
    expect(await turkish()).toEqual([]);
  }

  await page.reload(); // kept after a restart, together with the open work
  await expect(page.getByRole('heading', { name: 'Results' })).toBeVisible();
  await expect(page.getByLabel('Analysis name')).toHaveValue('B1');
  await expect(page.locator('html')).toHaveAttribute('lang', 'en');
  await page.getByRole('button', { name: 'Back to start' }).click();
  await expect(page.getByRole('region', { name: 'Recent analyses' })).toContainText('Force–extension');
  expect(await turkish()).toEqual([]);
  await page.getByRole('button', { name: 'TR', exact: true }).click();
  await expect(page.getByText('Çekme testi dosyanı buraya bırak')).toBeVisible();
  expect(errors).toEqual([]);
});

test('a file that cannot be read any more while its work is open: the reason is shown', async ({ page }) => {
  await openMat(page);
  await page.getByRole('button', { name: 'Örnek veriyle dene' }).click();
  await expect(page.getByText('GPa').first()).toBeVisible({ timeout: 3000 * slow });
  await page.route('**/api/mat/analyze', (r) => r.fulfill({ status: 422, json: { error: { message: 'Dosya okunamadı.', field: 'read' } } }));
  await openMatRow(page, FILE_ROW);
  await page.getByLabel('Poisson ν').fill('0,31');
  await expect(page.locator('.step').getByRole('alert').filter({ hasText: 'Dosya okunamadı.' })).toBeVisible();
});
