import path from 'node:path';
import { readFile } from 'node:fs/promises';
import { test, expect, type Locator, type Page } from '@playwright/test';
import { AP50, closeMatRow, FILE_ROW, goButton, openMat, openMatRow } from './steps';

// The look and the handling of the Malzeme screen; what it calculates is in material.spec.ts.
const TEST = path.resolve(process.cwd(), '../validation/al6061/T_020_A_1_test.csv');
const lo = (page: Page) => page.getByRole('slider', { name: 'Aralık başlangıcı (MPa)' });
const hi = (page: Page) => page.getByRole('slider', { name: 'Aralık sonu (MPa)' });
const rangeRow = (page: Page) => page.locator('.step .row-link', { hasText: 'E hesap aralığı' });
const now = async (h: Locator) => Number(await h.getAttribute('aria-valuenow'));
const middle = async (h: Locator) => { const b = (await h.boundingBox())!; return { x: b.x + b.width / 2, y: b.y + b.height / 2 }; };

async function load(page: Page): Promise<void> {
  await openMat(page);
  await page.locator('.step input[type=file]').first().setInputFiles(TEST);
  await expect(page.locator('.step .results .pm')).toHaveCount(2);
  await expect(hi(page)).toBeVisible();
}
/** Three tests of one material, 3 % apart. */
async function three(page: Page): Promise<void> {
  const [head, ...rows] = (await readFile(TEST, 'utf8')).trim().split(/\r?\n/);
  await page.locator('.step input[type=file]').first().setInputFiles([1, 1.03, 0.97].map((k, i) => ({ name: `d${i + 1}.csv`, mimeType: 'text/csv',
    buffer: Buffer.from([head, ...rows.map((r) => { const v = r.split(','); return [v[0], String(Number(v[1]) * k), ...v.slice(2)].join(','); })].join('\n')) })));
  await expect(page.getByRole('heading', { name: 'Ortalama (3 numune)' })).toBeVisible();
}
/** Files held over the window, or let go. */
const drag = (page: Page, type: 'dragenter' | 'dragover' | 'drop' | 'dragleave', name = 'x.csv', text = 'a,b\n1,2') => page.evaluate(([type, name, text]) => {
  const d = new DataTransfer();
  d.items.add(new File([text], name, { type: 'text/csv' }));
  window.dispatchEvent(new DragEvent(type, { dataTransfer: d, bubbles: true, cancelable: true }));
}, [type, name, text]);

test('the values on screen are those of the server', async ({ page }) => {
  await openMat(page);
  const answer = page.waitForResponse((r) => /\/api\/mat\/analyze$/.test(r.url()) && r.ok());
  await page.locator('.step input[type=file]').first().setInputFiles(TEST);
  const r = (await (await answer).json()).results;
  await expect(page.locator('.step .results .pm')).toHaveCount(2);
  const tr = (v: number, d: number) => v.toFixed(d).replace('.', ',');
  const want = [tr(r.E / 1000, 1), tr(r.rp02, 0), tr(r.uts, 0), `%${tr(r.af * 100, 1)}`];
  const shown = async () => page.locator('.step .results .val').evaluateAll((all) => all.map((v) => v.firstChild!.textContent!.trim()));
  expect(await shown()).toEqual(want);
  await openMatRow(page, 'Bütün sonuçlar');
  expect(await shown()).toEqual([want[0], want[1], want[2], `%${tr(r.ag * 100, 1)}`, want[3], tr(r.n, 3)]);
  await expect(page.locator('.step .r2')).toHaveText(`R² (E) = ${tr(r.r2, 4)}`);
});

test('the handles: dragged with the mouse, live, never past each other, Escape gives the old range back', async ({ page }) => {
  await load(page);
  const auto = await rangeRow(page).innerText();
  // both can be taken without zooming in
  for (const h of [lo(page), hi(page)]) {
    const b = (await h.boundingBox())!, m = await middle(h);
    expect(Math.min(b.width, b.height)).toBeGreaterThanOrEqual(24);
    expect(await h.evaluate((e, m) => e.contains(document.elementFromPoint(m.x, m.y)), m)).toBe(true);
  }
  const start = [await now(lo(page)), await now(hi(page))];
  const asked: number[][] = [];
  page.on('request', (r) => { if (/\/api\/mat\/analyze$/.test(r.url())) asked.push(r.postDataJSON().range); });

  let m = await middle(hi(page));
  await page.mouse.move(m.x, m.y);
  await page.mouse.down();
  await page.mouse.move(m.x, m.y - 40, { steps: 8 });
  const up = await now(hi(page));
  expect(up).toBeGreaterThan(start[1]);
  expect(await now(lo(page))).toBe(start[0]);
  await expect(hi(page).locator('.value')).toHaveCSS('opacity', '1');
  await expect(hi(page)).toContainText(`${up} MPa`);
  await expect(rangeRow(page)).toContainText(`${start[0]}–${up} MPa`);
  await expect.poll(() => asked.length).toBeGreaterThan(0); // calculated while it is still held
  expect(asked.length).toBeLessThan(8); // but not for every step
  expect(asked.at(-1)).toEqual([start[0], up]);
  await page.mouse.move(m.x, m.y + 600, { steps: 8 }); // far under the other one
  expect(await now(hi(page))).toBe(start[0] + 1);
  await page.keyboard.press('Escape');
  await expect(rangeRow(page)).toHaveText(auto, { useInnerText: true }); // automatic again, not the same numbers typed in
  expect([await now(lo(page)), await now(hi(page))]).toEqual(start);
  await page.mouse.move(m.x, m.y - 100); // the button is still down: nothing is held any more
  expect(await now(hi(page))).toBe(start[1]);
  await page.mouse.up();

  // let go: it stays
  m = await middle(lo(page));
  await page.mouse.move(m.x, m.y);
  await page.mouse.down();
  await page.mouse.move(m.x, m.y - 12, { steps: 4 });
  await page.mouse.up();
  const kept = await now(lo(page));
  expect(kept).toBeGreaterThan(start[0]);
  await openMatRow(page, 'E hesap aralığı');
  await expect(page.getByLabel('Başlangıç (MPa)')).toHaveValue(String(kept));
  await page.getByRole('button', { name: 'Otomatik' }).click();
  await expect(page.getByLabel('Başlangıç (MPa)')).toHaveValue(String(start[0]));
  expect(await now(lo(page))).toBe(start[0]);
});

test('the handles with the keyboard; an open row stays open when Escape ends a drag', async ({ page }) => {
  await load(page);
  const a = await now(lo(page)), b = await now(hi(page));
  await lo(page).focus();
  await page.keyboard.press('ArrowRight');
  await page.keyboard.press('Shift+ArrowUp');
  expect(await now(lo(page))).toBe(a + 11);
  await page.keyboard.press('End');
  expect(await now(lo(page))).toBe(b - 1);
  await page.keyboard.press('Home');
  expect(await now(lo(page))).toBe(0);
  await page.keyboard.press('Tab');
  await expect(hi(page)).toBeFocused();
  await expect(hi(page).locator('.knob')).toHaveCSS('outline-style', 'solid');
  await page.keyboard.press('ArrowLeft');
  expect(await now(hi(page))).toBe(b - 1);

  const box = await openMatRow(page, 'E hesap aralığı');
  const m = await middle(hi(page));
  await page.mouse.move(m.x, m.y);
  await page.mouse.down();
  await page.mouse.move(m.x, m.y - 30, { steps: 3 });
  await page.keyboard.press('Escape');
  await page.mouse.up();
  await expect(box).toBeVisible();
  expect(await now(hi(page))).toBe(b - 1);
  await page.keyboard.press('Escape'); // nothing in the hand: one step back
  await expect(box).toHaveCount(0);
  await expect(rangeRow(page)).toBeFocused();
});

test('the elastic part is one press away, and a handle can be set finely there', async ({ page }) => {
  await load(page);
  const top = async () => page.locator('.step .plot').evaluate((e) => (e as any)._fullLayout.xaxis.range[1] as number);
  const all = await top();
  await page.getByRole('button', { name: 'Yakın görünüm · elastik bölge' }).click();
  await expect.poll(top).toBeLessThan(all / 3);
  await expect(hi(page)).toBeVisible();
  const before = await now(hi(page)), m = await middle(hi(page));
  await page.mouse.move(m.x, m.y);
  await page.mouse.down();
  await page.mouse.move(m.x, m.y - 30, { steps: 3 });
  await page.mouse.up();
  expect(await now(hi(page))).toBeGreaterThan(before);
  await expect(page.locator('.step .left')).not.toHaveClass(/dim/);
  expect(await top()).toBeLessThan(all / 3); // the new result does not throw the zoom away
  await page.getByRole('button', { name: 'Geri al' }).click();
  await expect.poll(top).toBeCloseTo(all, 1);
});

test('no handles where there is no one range: a fixed E, the average, a table', async ({ page }) => {
  await load(page);
  await openMatRow(page, 'E hesap aralığı');
  await page.getByLabel('E sabit (GPa)').fill('70');
  await expect(page.getByText('E sabit: 70,0 GPa.')).toBeVisible();
  await expect(page.getByRole('slider')).toHaveCount(0);
  await page.getByLabel('E sabit (GPa)').fill('');
  await expect(hi(page)).toBeVisible();
  await closeMatRow(page);
  await three(page);
  await expect(page.locator('.step .plot .scatterlayer .trace')).not.toHaveCount(0);
  await expect(page.getByRole('slider')).toHaveCount(0);
  await openMatRow(page, 'Numuneler');
  await page.getByRole('button', { name: /d2\.csv/ }).click();
  await expect(hi(page)).toBeVisible();
  await page.getByRole('tab', { name: 'Gerçek eğri' }).click();
  await expect(page.locator('.step .plot')).toContainText('Gerçek gerilme, MPa');
  await expect(page.getByRole('slider')).toHaveCount(0);
  await page.getByRole('tab', { name: 'Test eğrisi' }).click();
  await expect(hi(page)).toBeVisible();
  await closeMatRow(page);
  await page.getByTestId('table-file').setInputFiles(AP50('AP50_malzeme.csv'));
  await expect(page.getByRole('heading', { name: 'Tablodaki değerler' })).toBeVisible();
  await expect(page.locator('.step .plot .scatterlayer .trace')).toHaveCount(1);
  await expect(page.getByRole('slider')).toHaveCount(0);
});

test('every row opens as a page and gives the keyboard back', async ({ page }) => {
  await load(page);
  for (const name of [FILE_ROW, 'E hesap aralığı', 'Numuneler', 'Workbench tablosu', 'Bütün sonuçlar']) {
    const row = page.locator('.step .row-link', { hasText: name });
    await row.focus();
    await page.keyboard.press('Enter');
    await expect(page.locator('.step').getByRole('heading', { name, exact: true })).toBeFocused();
    await expect(page.locator('.step .plot').first()).toBeVisible(); // the curve stays
    await page.locator('.step').getByRole('button', { name: '‹ Malzemeye dön' }).click();
    await expect(row).toBeFocused();
  }
});

test('a wrong value: the row says so, and the reason is in the panel and beside its box', async ({ page }) => {
  await load(page);
  await openMatRow(page, 'E hesap aralığı');
  await page.getByLabel('E sabit (GPa)').fill('5000');
  const why = page.locator('.step').getByRole('alert').filter({ hasText: /Sabit E 1 ile 1000 GPa/ });
  await expect(why).toHaveCount(1);
  await closeMatRow(page);
  await expect(rangeRow(page)).toContainText('hatalı');
  await expect(why).toHaveCount(1);
  await expect(page.getByText('Sonuçlar güncel değil')).toBeVisible();
  await expect(goButton(page)).toBeDisabled();
});

test('the empty screen: recent works, a file held over it, a bad file', async ({ page }) => {
  await openMat(page);
  const heading = page.getByRole('heading', { name: 'Çekme deneyi dosyanı buraya bırak' });
  await expect(heading).toBeVisible();
  const recent = page.getByRole('region', { name: 'Son çalışmalar' });
  await expect(recent).toHaveCount(0);
  await drag(page, 'dragenter');
  await drag(page, 'dragover');
  await expect(page.getByRole('heading', { name: 'Bırak, eğriyi çizeyim' })).toBeVisible();
  await expect(heading).toHaveCount(0);
  await drag(page, 'drop', 'bozuk.csv', 'merhaba');
  await expect(heading).toBeVisible();
  await expect(page.locator('.step').getByRole('alert')).toBeVisible();

  await page.getByRole('button', { name: 'Örnek veriyle dene' }).focus();
  await page.keyboard.press('Enter');
  await expect(page.locator('.step .results .pm')).toHaveCount(2);
  await expect(page.locator('.step h2[tabindex]').first()).toBeFocused(); // the pressed button is gone
  await openMatRow(page, FILE_ROW);
  await drag(page, 'dragenter');
  await drag(page, 'dragover');
  await expect(page.locator('.overlay')).toBeVisible();
  await drag(page, 'drop', 'T.csv', await readFile(TEST, 'utf8')); // another file over an open one: it takes its place
  await expect(page.locator('.step .from')).toContainText('T.csv');
  await expect(page.locator('.overlay')).toHaveCount(0);
  await page.getByRole('button', { name: 'Boş hâle dön' }).click();
  await expect(recent.getByRole('listitem')).toHaveCount(2);
});

test('nothing is cut off or covered: four widths, two heights, two languages', async ({ page }) => {
  await load(page);
  try {
    for (const lang of ['TR', 'EN']) {
      await page.getByRole('button', { name: lang, exact: true }).click();
      for (const width of [900, 1000, 1360, 1700]) for (const height of [765, 950]) {
        await page.setViewportSize({ width, height });
        await expect.poll(() => page.locator('.step .plot').evaluate((e) => Math.abs(e.querySelector('.main-svg')!.getBoundingClientRect().height - e.getBoundingClientRect().height))).toBeLessThan(2);
        const at = await page.evaluate(() => {
          const r = (s: string) => document.querySelector(s)!.getBoundingClientRect();
          const pane = document.querySelector('.step .pane')!;
          return { wide: document.documentElement.scrollWidth, side: pane.scrollWidth - pane.clientWidth, chart: r('.step .chart'), under: r('.step .under'), left: r('.step .left'), pane: r('.step .pane'),
            go: r('.step .go .primary'), tight: [...document.querySelectorAll('.step .results .row, .step .row-link')].filter((e) => e.scrollWidth > e.clientWidth + 1).length };
        });
        const where = `${lang} ${width}x${height}`;
        expect(at.wide, where).toBeLessThanOrEqual(width);
        expect(at.side, where).toBeLessThanOrEqual(0);
        expect(at.tight, where).toBe(0);
        expect(at.under.bottom, where).toBeLessThanOrEqual(at.left.bottom);
        if (width >= 1000) {
          expect(at.under.right, where).toBeLessThanOrEqual(at.pane.left);
          expect(at.go.bottom, where).toBeLessThanOrEqual(height);
        } else expect(at.left.bottom, where).toBeLessThanOrEqual(at.pane.top + 1);
      }
    }
  } finally {
    await page.request.put('/api/settings', { data: { lang: 'tr' } });
  }
});

test.describe('with a finger', () => {
  test.use({ hasTouch: true });
  test('a handle follows it and the page does not scroll', async ({ page }) => {
    await load(page);
    const b = (await hi(page).boundingBox())!;
    expect(Math.min(b.width, b.height)).toBeGreaterThanOrEqual(44);
    const before = await now(hi(page)), other = await now(lo(page)), m = await middle(hi(page));
    const cdp = await page.context().newCDPSession(page);
    const touch = (type: 'touchStart' | 'touchMove' | 'touchEnd', y?: number) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: y === undefined ? [] : [{ x: m.x, y }] });
    await touch('touchStart', m.y);
    for (let i = 1; i <= 6; i++) await touch('touchMove', m.y - i * 8);
    await touch('touchEnd');
    expect(await now(hi(page))).toBeGreaterThan(before + 10);
    expect(await now(lo(page))).toBe(other);
    expect(await page.evaluate(() => scrollY)).toBe(0);
  });
});
