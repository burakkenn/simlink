import { test, expect, type Page } from '@playwright/test';
import { analysis, onSim, openMat, openRow, openTensile, pick, simButton, size, sizeBox, tableRows } from './steps';

// The pick screen. No plate is solved here: the first smoke test expects a server without a plate run.
const TEXT = {
  tr: { names: ['Delikli plaka', 'Çekme numunesi', 'Çentikli çekme'], examine: 'Bunu incele', back: 'Numune seç' },
  en: { names: ['Plate with a hole', 'Tensile specimen', 'Notched tensile specimen'], examine: 'Examine this', back: 'Choose specimen' },
};
const specimen = (page: Page, name: string) => page.getByRole('button', { name, exact: true });
const title = (page: Page) => page.locator('.pick h2');

/** The pick screen with the plate chosen, as on a server that has solved nothing. */
async function openPick(page: Page, settings: { theme?: 'light' | 'dark'; lang?: 'tr' | 'en' } = {}): Promise<string[]> {
  const errors: string[] = [];
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('pageerror', (e) => errors.push(e.message));
  await page.route('**/api/run', (r) => r.fulfill({ json:
    { state: 'boşta', i: 0, n: 0, rows: [], folder: null, error: null, template: null, stopping: false } }));
  await page.request.put('/api/settings', { data: { step: 'sim', theme: 'light', lang: 'tr', ...settings } });
  await page.goto('/');
  await expect(title(page)).toBeVisible();
  return errors;
}
/** Playwright waits until the button stands still, so the row has settled after a trial click. */
const settled = (page: Page, name: string) => specimen(page, name).click({ trial: true });

test.afterEach(async ({ request }) => { await request.put('/api/settings', { data: { step: 'mat', theme: 'light', lang: 'tr' } }); });

test('an error is said once: its line is not inside the part that is read out at every choice', async ({ page }) => {
  await openPick(page);
  await page.route('**/api/cases', (r) => r.fulfill({ status: 500, json: { message: 'Deneme hatası.', field: 'genel' } }));
  await specimen(page, 'Çentikli çekme').click();
  await expect(page.locator('.pick').getByRole('alert')).toBeVisible();
  await expect(page.locator('.pick [aria-live] h2')).toHaveText('Çentikli çekme');
  await expect(page.locator(':is([aria-live], [role=status], [role=alert]) :is([aria-live], [role=status], [role=alert])')).toHaveCount(0);
});

for (const theme of ['light', 'dark'] as const) for (const lang of ['tr', 'en'] as const) {
  test(`each specimen by mouse: ${theme}, ${lang}`, async ({ page }) => {
    const { names, examine, back } = TEXT[lang];
    const errors = await openPick(page, { theme, lang });
    await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
    await expect(title(page)).toHaveText(names[0]);
    for (const name of [names[1], names[2], names[0]]) {
      await specimen(page, name).click(); // the first click chooses
      await expect(title(page)).toHaveText(name);
      await expect(specimen(page, name)).toHaveAttribute('aria-pressed', 'true');
      await expect(page.locator('.specimen[aria-pressed=true]')).toHaveCount(1);
      await specimen(page, name).click(); // the second opens it
      await expect(analysis(page, name)).toBeVisible();
      await page.getByRole('button', { name: back }).click();
      await expect(title(page)).toHaveText(name);
      await page.getByRole('button', { name: examine }).click();
      await expect(analysis(page, name)).toBeVisible();
      await simButton(page).click();
      await expect(title(page)).toHaveText(name);
    }
    // the stage is not blank: metal takes far more bytes than the same piece of empty ground
    await settled(page, names[0]);
    const box = (await specimen(page, names[0]).boundingBox())!;
    const metal = await page.screenshot({ clip: box });
    const ground = await page.screenshot({ clip: { ...box, x: 4, width: Math.min(box.width, box.x - 8) }, style: '.bays { visibility: hidden }' });
    expect(metal.length).toBeGreaterThan(4 * ground.length);
    expect(errors).toEqual([]);
  });
}

test('keyboard only: arrows choose, Enter opens, Escape comes back', async ({ page }) => {
  const errors = await openPick(page);
  await settled(page, 'Delikli plaka');
  await page.mouse.move(2, 400);
  await page.keyboard.press('ArrowRight'); // nothing has the focus yet
  await expect(title(page)).toHaveText('Çekme numunesi');
  await expect(specimen(page, 'Çekme numunesi')).toBeFocused();
  expect(await specimen(page, 'Çekme numunesi').evaluate((e) => getComputedStyle(e).outlineStyle)).toBe('solid');
  await page.keyboard.press('ArrowRight');
  await page.keyboard.press('ArrowRight'); // already the last one
  await expect(title(page)).toHaveText('Çentikli çekme');
  await page.keyboard.press('Enter');
  await expect(analysis(page, 'Çentikli çekme')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(specimen(page, 'Çentikli çekme')).toBeFocused();
  await page.keyboard.press('ArrowLeft');
  await page.keyboard.press('ArrowLeft');
  await expect(title(page)).toHaveText('Delikli plaka');
  await page.keyboard.press('Enter');
  await expect(analysis(page, 'Delikli plaka')).toBeVisible();
  await page.keyboard.press('Escape');
  // Tab reaches a specimen without choosing it; Enter chooses, Enter again opens
  await page.keyboard.press('Tab');
  await expect(specimen(page, 'Çekme numunesi')).toBeFocused();
  await expect(title(page)).toHaveText('Delikli plaka');
  await page.keyboard.press('Enter');
  await expect(title(page)).toHaveText('Çekme numunesi');
  await page.keyboard.press('Enter');
  await expect(analysis(page, 'Çekme numunesi')).toBeVisible();
  expect(errors).toEqual([]);
});

test('Yuvarlak / Yassı belongs to the tensile specimen and is kept', async ({ page }) => {
  await openPick(page);
  const shape = page.getByRole('group', { name: 'Model şekli' });
  await expect(shape).toHaveCount(0);
  await specimen(page, 'Çekme numunesi').click();
  await expect(page.getByText(/^Yuvarlak çubuk uzar/)).toBeVisible();
  await shape.getByRole('button', { name: 'Yassı' }).click();
  await expect(shape.getByRole('button', { name: 'Yassı' })).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByText(/^Levhadan kesilen yassı çubuk/)).toBeVisible();
  await expect(specimen(page, 'Çekme numunesi')).toHaveAttribute('aria-pressed', 'true');
  await specimen(page, 'Delikli plaka').click();
  await specimen(page, 'Çekme numunesi').click();
  await expect(shape.getByRole('button', { name: 'Yassı' })).toHaveAttribute('aria-pressed', 'true');
  await page.getByRole('button', { name: 'Bunu incele' }).click();
  await expect(size(page, 'Ölçü bölgesi genişliği W')).toBeVisible();
});

/** Everything the pick screen offers, without 3D. */
async function worksWithoutStage(page: Page) {
  await expect(page.locator('.specimen svg')).toHaveCount(3);
  await expect(page.locator('.stage canvas')).toBeHidden();
  for (const name of TEXT.tr.names) await expect(specimen(page, name)).toBeVisible();
  await specimen(page, 'Çentikli çekme').click();
  await expect(title(page)).toHaveText('Çentikli çekme');
  await page.keyboard.press('ArrowLeft');
  await expect(title(page)).toHaveText('Çekme numunesi');
  await page.getByRole('button', { name: 'Yassı' }).click();
  await expect(page.locator('.specimen svg')).toHaveCount(3);
  await specimen(page, 'Çekme numunesi').click();
  await expect(analysis(page, 'Yassı çekme')).toBeVisible();
}

test('a box left empty or with a text shows the size that will be solved', async ({ page }) => {
  await openPick(page);
  await pick(page, 'Delikli plaka');
  const box = sizeBox(page, 'Delik çapı d'), was = await box.inputValue();
  for (const typed of ['', '12 mm']) {
    await box.fill(typed);
    await expect(box).toHaveValue(typed); // not while it is typed
    await box.blur();
    await expect(box).toHaveValue(was);
  }
});

test('no WebGL: silhouettes, everything still works', async ({ page }) => {
  await page.addInitScript(() => {
    const real = HTMLCanvasElement.prototype.getContext as (...a: unknown[]) => unknown;
    HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, type: string, ...rest: unknown[]) {
      return type.includes('webgl') ? null : real.call(this, type, ...rest);
    } as typeof HTMLCanvasElement.prototype.getContext;
  });
  const errors = await openPick(page);
  await worksWithoutStage(page);
  expect(errors).toEqual([]);
});

test('WebGL lost on the way: silhouettes take over', async ({ page }) => {
  await openPick(page);
  await settled(page, 'Delikli plaka');
  await expect(page.locator('.specimen svg')).toHaveCount(0);
  await page.locator('.stage canvas').evaluate((c: HTMLCanvasElement) => c.getContext('webgl2')!.getExtension('WEBGL_lose_context')!.loseContext());
  await worksWithoutStage(page);
});

test('a finished run opens the result; Escape: picture, result, sizes, specimens', async ({ page }) => {
  await page.route('**/api/run/scene/**', (r) => r.abort()); // the picture stands in for the 3D
  await openTensile(page);
  await page.getByRole('button', { name: 'Çöz', exact: true }).click();
  await expect(page.getByText('Bitti', { exact: true })).toBeVisible();
  const onSizes = page.getByRole('button', { name: 'Numune seç' });
  await page.locator('.sim').getByRole('img', { name: /von Mises/ }).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.keyboard.press('Escape'); // only the picture
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await page.keyboard.press('Escape'); // result → sizes
  await expect(page.locator('.sizes')).toBeVisible();
  const box = sizeBox(page, 'Geçiş yarıçapı R');
  await box.focus();
  for (let i = 0; i < 3; i++) await page.keyboard.press('Escape'); // a box keeps its own Escape
  await expect(onSizes).toBeVisible();
  await box.blur();
  await openRow(page, 'Diğer ölçüler');
  await page.keyboard.press('Escape'); // page → sizes
  await expect(onSizes).toBeVisible();
  await page.keyboard.press('Escape'); // sizes → specimens
  await expect(title(page)).toHaveText('Çekme numunesi');
  await page.keyboard.press('Escape'); // nowhere further
  await expect(title(page)).toBeVisible();
  // a reload opens the finished run of its own specimen
  await page.reload();
  await expect(analysis(page, 'Çekme numunesi')).toBeVisible();
  await expect(await tableRows(page)).toHaveCount(1);
  await expect(page.locator('.sim thead th').nth(1)).toContainText('F'); // the main result comes before the sizes
});

test('a run that ends does not pull the user away from the specimens', async ({ page }) => {
  await openTensile(page);
  let release!: () => void;
  const held = new Promise<void>((r) => { release = r; });
  await page.route('**/api/run', async (r) => { if (r.request().method() === 'GET') await held; await r.continue(); });
  await page.getByRole('button', { name: 'Çöz', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Durdur' })).toBeVisible();
  await page.getByRole('button', { name: 'Numune seç' }).click();
  await expect(title(page)).toHaveText('Çekme numunesi');
  release();
  await expect(page.getByText('Bitti', { exact: true })).toBeVisible();
  await expect(title(page)).toBeVisible();
});

test('Geçmiş from the pick screen opens the list over the specimens', async ({ page }) => {
  await openPick(page);
  const history = page.getByRole('button', { name: 'Geçmiş' });
  await expect(history).toHaveAttribute('aria-expanded', 'false');
  await history.click();
  await expect(page.getByRole('heading', { name: 'Geçmiş', exact: true })).toBeVisible();
  await expect(history).toHaveAttribute('aria-expanded', 'true');
  await expect(title(page)).toBeVisible(); // the screen under it stays
  await page.keyboard.press('Escape');
  await expect(history).toHaveAttribute('aria-expanded', 'false');
  await expect(title(page)).toBeVisible(); // Escape closed the list, nothing else
  await history.click();
  await expect(page.getByRole('heading', { name: 'Geçmiş', exact: true })).toBeVisible();
});

test('nothing overlaps or runs out of the window, in both languages', async ({ page }) => {
  await openPick(page);
  for (const lang of ['tr', 'en'] as const) {
    await page.getByRole('button', { name: lang.toUpperCase(), exact: true }).click();
    for (const [width, height] of [[1360, 765], [1100, 700], [1000, 700], [900, 765]]) {
      await page.setViewportSize({ width, height });
      for (const name of TEXT[lang].names) {
        await settled(page, name);
        if ((await specimen(page, name).getAttribute('aria-pressed')) !== 'true') await specimen(page, name).click();
        await settled(page, name);
        const at = await page.evaluate(() => {
          const r = (s: string) => document.querySelector(s)!.getBoundingClientRect();
          const bar = [...document.querySelectorAll('header.bar > *')].map((e) => e.getBoundingClientRect());
          return { right: Math.max(...bar.map((b) => b.right)), low: Math.max(...bar.map((b) => b.bottom)), bar: r('header.bar').bottom,
            about: r('.about').right, acts: r('.acts').left, wide: document.documentElement.scrollWidth };
        });
        const where = `${lang} ${width} ${name}`;
        expect(at.right, where).toBeLessThanOrEqual(width);
        expect(at.low, where).toBeLessThanOrEqual(at.bar);
        expect(at.about, where).toBeLessThanOrEqual(at.acts);
        expect(at.wide, where).toBeLessThanOrEqual(width);
      }
    }
  }
});

test('a server that does not answer: the reason is on the screen', async ({ page }) => {
  await page.route('**/api/templates', (r) => r.fulfill({ status: 500, json: { error: { message: 'Sunucu hatası (500).', field: 'genel' } } }));
  await openMat(page);
  await simButton(page).click();
  await expect(onSim(page)).toBeVisible();
  await expect(page.getByRole('alert')).toBeVisible();
});
