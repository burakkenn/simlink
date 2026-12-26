import { test, expect, type Page } from '@playwright/test';
import { analysis, onSim, openMat, openRow, openSim, openTensile, pick, simButton, size, sizeBox, tableFromMalzeme, toSizes, tableRows } from './steps';
import { slow } from './server';

// "Ölçüler": the sliders, the rows and their pages, the layout.
const slider = (page: Page, label: string) => size(page, label).getByRole('slider');
const solve = (page: Page) => page.getByRole('button', { name: 'Çöz', exact: true });
const row = (page: Page, name: string) => page.locator('.row-link', { hasText: name });
const notched = async (page: Page) => { await openSim(page); await pick(page, 'Çentikli çekme'); await tableFromMalzeme(page); };

test.afterEach(async ({ request }) => { await request.put('/api/settings', { data: { step: 'mat', theme: 'light', lang: 'tr' } }); });

test('slider by mouse and by keyboard: the box always shows the same value', async ({ page }) => {
  await notched(page);
  const d = slider(page, 'Çentik dibi çapı d'), box = sizeBox(page, 'Çentik dibi çapı d');
  await expect(box).toHaveValue('6.35');
  const at = (await d.boundingBox())!, y = at.y + at.height / 2;
  const limits = async () => [await d.getAttribute('min'), await d.getAttribute('max')];
  const before = await limits();
  await page.mouse.move(at.x + at.width * 0.3, y);
  await page.mouse.down();
  await page.mouse.move(at.x + at.width * 0.45, y, { steps: 5 });
  const mid = Number(await box.inputValue());
  expect(mid).toBeGreaterThan(6.35);
  expect(Math.abs(mid / 0.05 - Math.round(mid / 0.05))).toBeLessThan(1e-6); // a round number
  expect(await limits()).toEqual(before);
  await page.mouse.move(at.x + at.width + 60, y, { steps: 5 }); // past the end
  expect(await limits()).toEqual(before);
  await page.mouse.up();
  expect(Number(await box.inputValue())).toBeCloseTo(15.85);
  await expect(size(page, 'Çentik dibi çapı d')).toContainText('elle');
  // typed: kept as it is, the thumb goes there
  await box.fill('6,37');
  expect(Number(await d.inputValue())).toBe(6.37);
  await d.focus();
  await expect(box).toHaveValue('6,37'); // taking the slider alone changes nothing
  await d.press('ArrowRight');
  await expect(box).toHaveValue('6.4');
  await d.press('ArrowLeft');
  await d.press('ArrowLeft');
  await expect(box).toHaveValue('6.3');
  await d.press('PageDown');
  await expect(box).toHaveValue('5.8');
  await d.press('Home');
  await expect(box).toHaveValue('2.55');
  await d.press('ArrowLeft');
  await expect(box).toHaveValue('2.55');
  expect(Number(await d.inputValue())).toBe(2.55);
});

test('a typed value outside the usual range stays; what is wrong stands under its size', async ({ page }) => {
  await notched(page);
  const d = size(page, 'Çentik dibi çapı d'), box = sizeBox(page, 'Çentik dibi çapı d');
  await box.fill('40');
  await expect(d.getByRole('alert')).toContainText('dış çaptan (D=12.7) küçük olmalı');
  await expect(box).toHaveValue('40');
  await expect(box).toHaveAttribute('aria-invalid', 'true');
  expect(await slider(page, 'Çentik dibi çapı d').getAttribute('max')).toBe('40');
  expect(Number(await slider(page, 'Çentik dibi çapı d').inputValue())).toBe(40);
  await expect(page.getByRole('alert')).toHaveCount(1); // not a second time at Çöz
  await box.fill('6.35');
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('an error in a closed row is on the row and named at Çöz', async ({ page }) => {
  await notched(page);
  await expect(row(page, 'Diğer ölçüler')).toContainText('5 ölçü');
  await openRow(page, 'Diğer ölçüler');
  await sizeBox(page, 'Ekstensometre boyu').fill('5');
  await expect(size(page, 'Ekstensometre boyu').getByRole('alert')).toContainText('uzun olmalı');
  await expect(sizeBox(page, 'Ekstensometre boyu')).toHaveAttribute('aria-invalid', 'true');
  await expect(page.locator('.page [aria-invalid]')).toHaveCount(1);
  const ink = await page.locator('.page h2').evaluate((e) => getComputedStyle(e).color);
  await expect(sizeBox(page, 'Ekstensometre boyu')).toHaveCSS('outline', `3px solid ${ink}`); // the focus look of the rest
  await expect(sizeBox(page, 'Ekstensometre boyu')).toHaveCSS('box-shadow', 'none');
  await toSizes(page);
  await expect(row(page, 'Diğer ölçüler')).toContainText('hatalı');
  await expect(page.getByRole('complementary').getByRole('alert')).toContainText(/Diğer ölçüler: 1 durum geçersiz, çözülmeyecek: .*uzun olmalı/);
  await openRow(page, 'Diğer ölçüler');
  await sizeBox(page, 'Ekstensometre boyu').fill('25.4');
  await toSizes(page);
  await expect(page.getByRole('alert')).toHaveCount(0);
  await expect(row(page, 'Diğer ölçüler')).toContainText('5 ölçü');
});

test('a swept size says so, its slider rests, and the row counts the cases', async ({ page }) => {
  await openSim(page);
  await openRow(page, 'Birden çok ölçü dene');
  await page.getByRole('button', { name: 'Delik çapı d', exact: true }).click();
  const boxes = page.locator('.row', { hasText: 'Delik çapı d' }).locator('input');
  for (const [i, v] of ['5', '25', '3'].entries()) await boxes.nth(i).fill(v);
  await toSizes(page);
  await expect(row(page, 'Birden çok ölçü dene')).toContainText('3 durum');
  await expect(slider(page, 'Delik çapı d')).toBeDisabled();
  await expect(slider(page, 'Plaka genişliği W')).toBeEnabled();
  await size(page, 'Delik çapı d').getByRole('button', { name: /3 değer denenecek/ }).click();
  await expect(page.getByRole('heading', { name: 'Birden çok ölçü dene' })).toBeFocused();
  await page.getByRole('button', { name: 'Delik çapı d', exact: true }).click();
  await toSizes(page);
  await expect(row(page, 'Birden çok ölçü dene')).toContainText('kapalı');
  await expect(slider(page, 'Delik çapı d')).toBeEnabled();
});

test('the rows of each specimen; the focus goes in and comes back, Escape too', async ({ page }) => {
  await openSim(page);
  const rows = page.locator('.row-link .name');
  await expect(rows).toHaveText(['Diğer ölçüler', 'Birden çok ölçü dene']);
  await pick(page, 'Çekme numunesi');
  await expect(rows).toHaveText(['Diğer ölçüler', 'Çatlak başlangıcı', 'Birden çok ölçü dene']);
  await page.getByRole('button', { name: 'Yassı' }).click();
  await expect(rows).toHaveText(['Diğer ölçüler', 'Çatlak başlangıcı', 'Birden çok ölçü dene']);
  await pick(page, 'Çentikli çekme');
  await expect(rows).toHaveText(['Diğer ölçüler', 'Test karşılaştırması', 'Çatlak başlangıcı', 'Birden çok ölçü dene']);
  for (const name of await rows.allTextContents()) {
    await row(page, name).focus();
    await page.keyboard.press('Enter');
    await expect(page.getByRole('heading', { name, exact: true })).toBeFocused();
    await page.keyboard.press('Escape');
    await expect(row(page, name)).toBeFocused();
    await page.keyboard.press('Enter');
    await page.getByRole('button', { name: 'Ölçülere dön' }).click();
    await expect(row(page, name)).toBeFocused();
  }
});

test('a run that ends while a page is open: the page stays, closing it shows the result', async ({ page }) => {
  await openTensile(page);
  let release!: () => void;
  const held = new Promise<void>((r) => { release = r; });
  await page.route('**/api/run', async (r) => { if (r.request().method() === 'GET') await held; await r.continue(); });
  await solve(page).click();
  await expect(page.getByRole('button', { name: 'Durdur' })).toBeVisible();
  await row(page, 'Diğer ölçüler').click();
  await expect(page.getByRole('button', { name: 'Durdur' })).toBeVisible(); // can be stopped from here too
  await expect(page.getByRole('progressbar')).toBeVisible();
  release();
  await expect(page.getByText('Bitti', { exact: true })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Diğer ölçüler', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Sonuca dön' }).click();
  await expect(page.getByRole('button', { name: 'Ölçülere dön' })).toBeFocused();
  await expect(await tableRows(page)).toHaveCount(1);
});

test('a run that fails while a page is open: the reason is on that page until it is closed', async ({ page }) => {
  await openTensile(page);
  let fail = false;
  await page.route('**/api/run', async (r) => {
    if (r.request().method() !== 'GET') return r.continue();
    if (!fail) return r.fulfill({ json: { state: 'çözülüyor', i: 0, n: 1, rows: [], folder: null, error: null, template: 'tensile', stopping: false } });
    return r.fulfill({ json: { state: 'hata', i: 0, n: 1, rows: [], folder: null, error: 'Deneme hatası.', template: 'tensile', stopping: false } });
  });
  await solve(page).click();
  await openRow(page, 'Diğer ölçüler');
  await expect(page.getByRole('button', { name: 'Durdur' })).toBeVisible();
  fail = true;
  await expect(page.locator('.page').getByRole('alert')).toHaveText('Deneme hatası.');
  await expect(page.getByRole('button', { name: 'Durdur' })).toHaveCount(0);
  await toSizes(page);
  await expect(page.getByRole('complementary').getByRole('alert')).toHaveText('Deneme hatası.'); // at Çöz
  await openRow(page, 'Diğer ölçüler');
  await expect(page.locator('.page').getByRole('alert')).toHaveCount(0);
});

test('the specimen turns by drag and by the arrow keys', async ({ page }) => {
  await openSim(page);
  const area = page.getByRole('group', { name: /^Numuneyi çevir/ });
  /** how much dark metal is on the stage: a plate shows less of it from the side */
  const metal = async () => {
    await page.waitForTimeout(1200);
    const png = (await page.screenshot({ clip: (await area.boundingBox())! })).toString('base64');
    return page.evaluate(async (data) => {
      const image = await createImageBitmap(await (await fetch(`data:image/png;base64,${data}`)).blob());
      const c = new OffscreenCanvas(image.width, image.height).getContext('2d')!;
      c.drawImage(image, 0, 0);
      const px = c.getImageData(0, 0, image.width, image.height).data;
      let n = 0;
      for (let i = 0; i < px.length; i += 4) if (px[i] < 165 && Math.abs(px[i] - px[i + 1]) < 12) n++;
      return n;
    }, png);
  };
  const front = await metal();
  const at = (await area.boundingBox())!;
  await page.mouse.move(at.x + 200, 400);
  await page.mouse.down();
  for (let i = 1; i <= 15; i++) await page.mouse.move(at.x + 200 + 15 * i, 400);
  const turned = await metal(); // still held: letting go would throw it on
  await page.mouse.up();
  expect(turned).toBeLessThan(0.8 * front);
  await page.getByRole('button', { name: 'Numune seç' }).click(); // the front again
  await page.getByRole('button', { name: 'Bunu incele' }).click();
  expect(await metal()).toBeGreaterThan(0.9 * front);
  await area.focus();
  await page.keyboard.press('ArrowRight');
  await page.waitForTimeout(800);
  expect(await metal()).toBeLessThan(0.8 * front);
  await expect(area).toBeFocused();
  await expect(analysis(page, 'Delikli plaka')).toBeVisible(); // the arrows do not choose another specimen here
});

/** Bytes of the ground under the panel: a specimen that reaches there costs far more. */
async function underPanel(page: Page): Promise<number> {
  const clip = await page.locator('.panel').evaluate((e) => {
    const r = e.getBoundingClientRect();
    (e as HTMLElement).style.visibility = 'hidden';
    return { x: r.x, y: r.y, width: r.width, height: r.height };
  });
  const shot = await page.screenshot({ clip });
  await page.locator('.panel').evaluate((e) => { (e as HTMLElement).style.visibility = ''; });
  return shot.length;
}

test('nothing overlaps or runs out: four shapes, both languages, down to 900 px', async ({ page }) => {
  test.setTimeout(120_000 * slow);
  await openSim(page);
  const NAMES = { tr: ['Delikli plaka', 'Çekme numunesi', 'Yassı', 'Çentikli çekme'], en: ['Plate with a hole', 'Tensile specimen', 'Flat', 'Notched tensile specimen'] };
  for (const lang of ['tr', 'en'] as const) {
    await page.getByRole('button', { name: lang.toUpperCase(), exact: true }).click();
    for (const name of NAMES[lang]) {
      if (/^(Yassı|Flat)$/.test(name)) await page.getByRole('button', { name, exact: true }).click();
      else {
        await pick(page, name);
        const round = page.getByRole('button', { name: /^(Yuvarlak|Round)$/ });
        if (await round.isVisible()) await round.click();
      }
      for (const [width, height] of [[1360, 765], [1000, 765], [900, 765]]) {
        await page.setViewportSize({ width, height });
        const where = `${lang} ${width} ${name}`;
        const at = await page.evaluate(() => {
          const r = (s: string) => { const b = document.querySelector(s)!.getBoundingClientRect(); return { l: b.left, t: b.top, r: b.right, b: b.bottom }; };
          const p = document.querySelector('.panel')!;
          const parts = [...p.querySelectorAll('button, input, h2, .name, .state, .from, .num')].map((e) => e.getBoundingClientRect());
          const crossed = [...p.querySelectorAll('.top, .row-link, .nav, .line')].flatMap((line) => {
            const c = [...line.children].map((e) => e.getBoundingClientRect());
            return c.flatMap((a, i) => c.slice(i + 1).filter((b) => a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1).map(() => line.textContent));
          });
          return { bar: r('header.bar'), stage: r('.beside'), panel: r('.panel'), left: Math.min(...parts.map((b) => b.left)), right: Math.max(...parts.map((b) => b.right)),
            crossed, inner: p.scrollWidth - p.clientWidth, wide: document.documentElement.scrollWidth };
        });
        expect(at.crossed, where).toEqual([]);
        expect(at.panel.t, where).toBeGreaterThanOrEqual(at.bar.b - 1);
        expect(at.stage.t, where).toBeGreaterThanOrEqual(at.bar.b - 1);
        if (width >= 1000) expect(at.stage.r, where).toBeLessThanOrEqual(at.panel.l + 1);
        else expect(at.stage.b, where).toBeLessThanOrEqual(at.panel.t + 1);
        expect(at.left, where).toBeGreaterThanOrEqual(at.panel.l);
        expect(at.right, where).toBeLessThanOrEqual(at.panel.r);
        expect(at.inner, where).toBe(0);
        expect(at.wide, where).toBeLessThanOrEqual(width);
        await page.waitForTimeout(700); // the specimen finds its place
        expect(await underPanel(page), where).toBeLessThan(8000);
      }
      await page.setViewportSize({ width: 1360, height: 765 });
    }
  }
});

test('a very wide plate stays beside the panel', async ({ page }) => {
  await openSim(page);
  await sizeBox(page, 'Plaka genişliği W').fill('900');
  await page.waitForTimeout(700);
  expect(await underPanel(page)).toBeLessThan(8000);
});

test('dark theme: the panel stands on the dark ground', async ({ page }) => {
  await openSim(page);
  await page.getByRole('button', { name: /temaya/ }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  const colours = () => page.evaluate(() => ({ body: getComputedStyle(document.body).backgroundColor, panel: getComputedStyle(document.querySelector('.panel')!).backgroundColor,
    text: getComputedStyle(document.querySelector('.size .name')!).color }));
  const light = (c: string) => c.match(/[\d.]+/g)!.slice(0, 3).map(Number).reduce((a, b) => a + b) / 3;
  await expect.poll(async () => { const c = await colours(); return light(c.text) - light(c.panel); }).toBeGreaterThan(120);
  await expect.poll(async () => { const c = await colours(); return c.body === c.panel; }).toBe(true);
});

test('without WebGL the sizes show a drawing that follows them', async ({ page }) => {
  await page.addInitScript(() => {
    const real = HTMLCanvasElement.prototype.getContext as (...a: unknown[]) => unknown;
    HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, type: string, ...rest: unknown[]) {
      return type.includes('webgl') ? null : real.call(this, type, ...rest);
    } as typeof HTMLCanvasElement.prototype.getContext;
  });
  await openSim(page);
  const drawing = page.locator('.drawn svg');
  await expect(drawing).toBeVisible();
  const before = await drawing.innerHTML();
  await sizeBox(page, 'Delik çapı d').fill('20');
  await expect.poll(() => drawing.innerHTML()).not.toBe(before);
});

test('until the server answers: a line that says so, then the screen', async ({ page }) => {
  await openMat(page);
  let release!: () => void;
  const held = new Promise<void>((r) => { release = r; });
  await page.route('**/api/templates', async (r) => { await held; await r.continue(); });
  await page.reload();
  await simButton(page).click();
  await expect(page.getByText('Yükleniyor…')).toBeVisible();
  release();
  await expect(onSim(page)).toBeVisible();
  await expect(page.getByText('Yükleniyor…')).toHaveCount(0);
});
