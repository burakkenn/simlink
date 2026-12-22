import { test, expect, type Locator, type Page } from '@playwright/test';
import { analysis, closeHistory, FILE_ROW, goOn, openHistory, openMat, openMatRow, openRow, openSim, openTensile, pick, sizeBox, specimenBox, toSizes } from './steps';

// Geçmiş: the drawer with the runs of the past.
const bar = (page: Page) => page.getByRole('button', { name: /^(Geçmiş|Run history)$/ });
const drawer = (page: Page) => page.locator('section.history');
const heading = (page: Page) => drawer(page).getByRole('heading');
const scale = (page: Page) => page.getByRole('img', { name: /^Renk ölçeği/ });
const opacity = (row: Locator) => row.locator('.acts').evaluate((e) => Number(getComputedStyle(e).opacity));

async function solve(page: Page, d: string): Promise<void> {
  await toSizes(page);
  await sizeBox(page, 'Delik çapı d').fill(d);
  await page.getByRole('button', { name: /^Çöz/ }).click();
  await expect(page.locator('.sum')).toBeVisible();
}
/** `n` runs of the four specimens, newest first; none of them is open. */
const listed = (page: Page, n: number) => page.route('**/api/runs', (r) => r.fulfill({ json: Array.from({ length: n }, (_, i) => {
  const template = ['flat', 'tensile', 'notched', 'plate'][i % 4], day = String(28 - Math.floor(i / 2)).padStart(2, '0');
  return { folder: `C:\\runs\\${i}`, name: `202609${day}-154${i % 10}00_${template}`, label: `${Number(day)} Eyl 15:4${i % 10}`, template,
    n: i % 4 === 3 ? 4 : 1, n_ok: i % 4 === 3 ? 3 : 1, summary: i % 4 === 3 ? 'Kt 2.13–2.73' : 'F_max 34.9 kN', note: i % 4 === 3 ? 'd taraması · ters çözüm var' : '' };
}) }));
const still = (page: Page) => drawer(page).evaluate((e) => Promise.all(e.getAnimations().map((a) => a.finished)).then(() => true));

test.afterEach(async ({ request }) => { await request.put('/api/settings', { data: { step: 'mat', theme: 'light', lang: 'tr' } }); });

test('an old run with 3D is opened from the specimens; Son çözüme dön brings back the result and what was typed', async ({ page }) => {
  await openSim(page);
  await solve(page, '8');
  await solve(page, '12');
  await toSizes(page);
  await sizeBox(page, 'Delik çapı d').fill('17');
  const sweep = await openRow(page, 'Birden çok ölçü dene');
  await sweep.getByRole('button', { name: 'Plaka genişliği W' }).click();
  await toSizes(page);
  await page.getByRole('button', { name: 'Numune seç' }).click();
  const file = page.waitForResponse((r) => r.url().includes('/api/run/scene/'));
  await (await openHistory(page)).nth(1).getByRole('button', { name: 'Aç' }).click();
  await expect(drawer(page)).toHaveCount(0);
  await expect(page.locator('.sum').getByRole('heading', { name: 'Delikli plaka' })).toBeFocused();
  await expect(page.getByText(/^Eski çalışma açık: /)).toBeVisible();
  expect((await file).ok()).toBe(true);
  await expect(scale(page)).toBeVisible();
  await expect(page.locator('.stage canvas')).toBeVisible();
  await toSizes(page);
  await expect(sizeBox(page, 'Delik çapı d')).toHaveValue('8');
  await expect(page.getByRole('button', { name: 'Çöz', exact: true })).toBeVisible();
  // a second one does not take the place of what was typed
  await (await openHistory(page)).nth(0).getByRole('button', { name: 'Aç' }).click();
  await page.getByRole('button', { name: 'Son çözüme dön' }).click();
  await expect(page.getByText(/^Eski çalışma açık: /)).toHaveCount(0);
  await expect(scale(page)).toBeVisible();
  await toSizes(page);
  await expect(sizeBox(page, 'Delik çapı d')).toHaveValue('17');
  await expect(page.getByRole('button', { name: 'Çöz (5 durum)' })).toBeVisible();
});

test('a size changed after opening an old run stays on the way back', async ({ page }) => {
  await openSim(page);
  await solve(page, '8');
  await solve(page, '12');
  await toSizes(page);
  await sizeBox(page, 'Delik çapı d').fill('17');
  await sizeBox(page, 'Plaka genişliği W').fill('70');
  await (await openHistory(page)).nth(1).getByRole('button', { name: 'Aç' }).click();
  await expect(page.getByText(/^Eski çalışma açık: /)).toBeVisible();
  await toSizes(page);
  await expect(sizeBox(page, 'Plaka genişliği W')).not.toHaveValue('70');
  await sizeBox(page, 'Delik çapı d').fill('30');
  await page.getByRole('button', { name: 'Son çözüme dön' }).click();
  await expect(page.getByText(/^Eski çalışma açık: /)).toHaveCount(0);
  await expect(sizeBox(page, 'Plaka genişliği W')).toHaveValue('70');
  await expect(sizeBox(page, 'Delik çapı d')).toHaveValue('30');
});

test('a reload with an old run open: the way back still brings what was typed', async ({ page }) => {
  await openSim(page);
  await solve(page, '8');
  await solve(page, '12');
  await toSizes(page);
  await sizeBox(page, 'Delik çapı d').fill('17');
  await (await openHistory(page)).nth(1).getByRole('button', { name: 'Aç' }).click();
  await expect(page.getByText(/^Eski çalışma açık: /)).toBeVisible();
  await page.reload();
  await expect(page.getByText(/^Eski çalışma açık: /)).toBeVisible();
  await toSizes(page);
  await expect(sizeBox(page, 'Delik çapı d')).toHaveValue('8');
  await page.getByRole('button', { name: 'Son çözüme dön' }).click();
  await expect(page.getByText(/^Eski çalışma açık: /)).toHaveCount(0);
  await toSizes(page);
  await expect(sizeBox(page, 'Delik çapı d')).toHaveValue('17');
  await page.reload(); // no old run is open any more: what was typed is still there, and nothing of the old run
  await toSizes(page);
  await expect(sizeBox(page, 'Delik çapı d')).toHaveValue('17');
  await expect(page.getByText(/^Eski çalışma açık: /)).toHaveCount(0);
});

test('a reload in the ordinary state: sizes, sweep and crack limit are there again, and an outdated result says so', async ({ page }) => {
  const mark = page.getByText('Bu sonuç, şu anki ölçü ya da malzemeyle çözülmedi.');
  await openSim(page);
  await solve(page, '8');
  await expect(mark).toHaveCount(0);
  await toSizes(page);
  await sizeBox(page, 'Delik çapı d').fill('17');
  await pick(page, 'Çentikli çekme');
  const crack = await openRow(page, 'Çatlak başlangıcı');
  await crack.getByRole('button', { name: 'Elle gir' }).click();
  await crack.locator('input').first().fill('0.42');
  const sweep = await openRow(page, 'Birden çok ölçü dene');
  await sweep.getByRole('button', { name: /^Çentik dibi çapı d$/ }).click();
  await sweep.locator('.row input').nth(0).fill('6.5');
  await page.reload();
  await expect(page.locator('.sum')).toBeVisible(); // the last result; the box of its specimen says 17 now
  await expect(mark).toBeVisible();
  expect(await mark.evaluate((e) => [e.className.split(' ')[0], !!e.closest('.verdict')])).toEqual(['warn', true]);
  await page.getByRole('button', { name: 'EN', exact: true }).click();
  await expect(page.getByText('This result was not solved with the current dimensions or material.')).toBeVisible();
  await page.getByRole('button', { name: 'TR', exact: true }).click();
  await toSizes(page);
  await expect(sizeBox(page, 'Delik çapı d')).toHaveValue('17');
  await pick(page, 'Çentikli çekme');
  await expect((await openRow(page, 'Çatlak başlangıcı')).locator('input').first()).toHaveValue('0.42');
  await expect((await openRow(page, 'Birden çok ölçü dene')).locator('.row input').nth(0)).toHaveValue('6.5');
});

test('table and report of a run that another page has replaced are refused in words', async ({ page }) => {
  await openSim(page);
  await solve(page, '8');
  await expect(scale(page)).toBeVisible();
  const { folder } = await (await page.request.get('/api/run')).json();
  await solve(page, '12');
  await expect(scale(page)).toBeVisible();
  expect((await page.request.post('/api/runs/open', { data: { folder } })).ok()).toBe(true); // another page
  const said = page.locator('.acts .err');
  await page.getByRole('button', { name: 'Tabloyu indir' }).click();
  await expect(said).toHaveText(["Bu çalışma SimLink'te artık açık değil. Geçmiş'ten yeniden açıp tekrar dene."]);
  await page.evaluate(() => { (window as any).showSaveFilePicker = undefined; });
  await page.getByRole('button', { name: 'Raporu kaydet' }).click();
  await expect(said).toHaveCount(2);
  await page.getByRole('button', { name: 'EN', exact: true }).click();
  await expect(said.first()).toContainText('no longer open');
  await page.getByRole('button', { name: 'TR', exact: true }).click();
});

test('the same with a tensile run and its test in Malzeme: the sizes stay those of the run', async ({ page }) => {
  await openTensile(page);
  await openMat(page);
  await openMatRow(page, FILE_ROW);
  await specimenBox(page, 'Çap D').locator('input').fill('10');
  await goOn(page);
  await toSizes(page);
  const D = () => sizeBox(page, 'Ölçü bölgesi çapı D');
  await expect(D()).toHaveValue('10'); // from the test
  for (const d of ['9', '11']) {
    await toSizes(page);
    await D().fill(d);
    await page.getByRole('button', { name: /^Çöz/ }).click();
    await expect(scale(page)).toBeVisible();
  }
  await (await openHistory(page)).nth(1).getByRole('button', { name: 'Aç' }).click();
  await expect(page.getByText(/^Eski çalışma açık: /)).toBeVisible();
  await toSizes(page);
  await expect(D()).toHaveValue('9');
  const again = page.waitForResponse((r) => r.url().endsWith('/api/material/fit'));
  await page.reload();
  expect((await again).ok()).toBe(true);
  await toSizes(page);
  await expect(page.locator('.sim .summary .vals')).toContainText('GPa');
  await expect(D()).toHaveValue('9');
  await page.getByRole('button', { name: 'Son çözüme dön' }).click();
  await toSizes(page);
  await expect(D()).toHaveValue('11');
});

test('Son çözüme dön refused by the server: said on the screen, and the old run is gone', async ({ page }) => {
  await openSim(page);
  await solve(page, '8');
  await solve(page, '12');
  await (await openHistory(page)).nth(1).getByRole('button', { name: 'Aç' }).click();
  await expect(page.getByText(/^Eski çalışma açık: /)).toBeVisible();
  expect((await page.request.post('/api/runs/back')).ok()).toBe(true); // another tab
  await page.getByRole('button', { name: 'Son çözüme dön' }).click();
  await expect(page.locator('.sum').getByRole('alert')).toHaveText('Açık eski bir çalışma yok.');
  await expect(page.getByText(/^Eski çalışma açık: /)).toHaveCount(0);
  await toSizes(page);
  await expect(sizeBox(page, 'Delik çapı d')).toHaveValue('12');
});

test('nothing solved yet: the way back leads to the typed sizes', async ({ page }) => {
  await openSim(page);
  await solve(page, '9'); // there is something to open
  const idle = { state: 'boşta', i: 0, n: 0, rows: [], folder: null, error: null, template: null, stopping: false };
  await page.route('**/api/run', (r) => r.fulfill({ json: idle }));
  await page.route('**/api/runs/back', (r) => r.fulfill({ json: idle }));
  await page.reload();
  await pick(page, 'Çentikli çekme');
  await sizeBox(page, 'Çentik yarıçapı r').fill('3.3');
  await (await openHistory(page)).first().getByRole('button', { name: 'Aç' }).click();
  await expect(analysis(page, 'Delikli plaka')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Son çözüme dön' })).toHaveCount(0);
  await page.getByRole('button', { name: 'Yazdığım ölçülere dön' }).click();
  await expect(analysis(page, 'Çentikli çekme')).toBeVisible();
  await expect(sizeBox(page, 'Çentik yarıçapı r')).toHaveValue('3.3');
});

test('keyboard: the focus goes in, along the rows and back; leaving the drawer closes it', async ({ page }) => {
  await listed(page, 3);
  await openSim(page);
  await bar(page).focus();
  await page.keyboard.press('Enter');
  await expect(heading(page)).toBeFocused();
  await expect(bar(page)).toHaveAttribute('aria-expanded', 'true');
  const rows = await openHistory(page);
  await expect(rows).toHaveCount(3);
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Aç: Çekme, yassı, 28 Eylül 15:40', exact: true })).toBeFocused();
  await page.keyboard.press('Tab');
  const second = rows.nth(1).getByRole('button', { name: 'Aç: Çekme, yuvarlak, 28 Eylül 15:41', exact: true });
  await expect(second).toBeFocused();
  expect(await second.evaluate((e) => getComputedStyle(e).outlineStyle)).toBe('solid');
  await expect.poll(() => opacity(rows.nth(1))).toBe(1);
  await expect.poll(() => opacity(rows.nth(0))).toBe(0);
  await page.keyboard.press('Escape'); // only the drawer
  await expect(drawer(page)).toHaveCount(0);
  await expect(bar(page)).toBeFocused();
  await expect(page.locator('.sizes')).toBeVisible();
  await page.keyboard.press('Enter');
  await expect(rows).toHaveCount(3);
  for (let i = 0; i < 4; i++) await page.keyboard.press('Tab');
  await expect(drawer(page)).toHaveCount(0);
  expect(await page.evaluate(() => !!document.activeElement?.closest('.sim'))).toBe(true);
});

test('a click beside it only closes it; the words of the bar stay in use', async ({ page }) => {
  await listed(page, 3);
  await openSim(page);
  await page.getByRole('button', { name: 'Numune seç' }).click();
  const other = page.getByRole('button', { name: 'Çekme numunesi', exact: true });
  await other.click({ trial: true });
  await openHistory(page);
  await still(page);
  await page.getByRole('button', { name: 'EN', exact: true }).click();
  await expect(heading(page)).toHaveText('Run history');
  await expect(drawer(page).getByText('28 September 15:40, 34.9 kN')).toBeVisible();
  await page.getByRole('button', { name: 'TR', exact: true }).click();
  await expect(heading(page)).toHaveText('Geçmiş');
  const at = (await page.getByRole('button', { name: 'Delikli plaka', exact: true }).boundingBox())!;
  await page.mouse.click(at.x + at.width / 2, at.y + at.height / 2);
  await expect(drawer(page)).toHaveCount(0);
  await expect(bar(page)).toBeFocused();
  await expect(page.locator('.pick h2')).toHaveText('Delikli plaka'); // the chosen specimen was not pressed again
  await openHistory(page);
  await page.getByRole('button', { name: 'Simülasyon', exact: true }).click();
  await expect(drawer(page)).toHaveCount(0);
});

test('comparing keeps the drawer open; a run without a curve says so there', async ({ page }) => {
  await openSim(page);
  await solve(page, '8');
  await solve(page, '12');
  const rows = await openHistory(page), button = rows.nth(1).getByRole('button', { name: 'Karşılaştır' });
  await button.click();
  await expect(button).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('.sum svg .old-case')).toHaveCount(1);
  await page.mouse.move(5, 400);
  await heading(page).focus();
  await expect.poll(() => opacity(rows.nth(1))).toBe(1); // the compared run keeps its buttons
  await page.route('**/api/runs/curves*', (r) => r.fulfill({ json: { template: 'plate', label: 'x', curves: [] } }));
  await rows.nth(2).getByRole('button', { name: 'Karşılaştır' }).click();
  const said = drawer(page).getByRole('alert');
  await expect(said).toHaveText('Bu çalışmada karşılaştırılacak eğri yok.');
  // nothing lies over it
  expect(await said.evaluate((e) => { const b = e.getBoundingClientRect(); return e.contains(document.elementFromPoint(b.x + 20, b.y + b.height / 2)); })).toBe(true);
  await expect(button).toHaveAttribute('aria-pressed', 'true'); // the comparison there was stays
  await button.click();
  await expect(button).toHaveAttribute('aria-pressed', 'false');
  await expect(page.locator('.sum svg .old-case')).toHaveCount(0);
  await expect(drawer(page)).toBeVisible();
});

test('a run that cannot be opened: the reason is in the drawer', async ({ page }) => {
  await listed(page, 3);
  await openSim(page);
  await page.route('**/api/runs/open', (r) => r.fulfill({ status: 409, json: { error: { message: 'Zaten bir çözüm sürüyor.', field: 'history' } } }));
  await (await openHistory(page)).first().getByRole('button', { name: 'Aç' }).click();
  await expect(drawer(page).getByRole('alert')).toHaveText('Zaten bir çözüm sürüyor.');
});

test('the newest run shows its buttons until another row is in use', async ({ page }) => {
  await listed(page, 6);
  await openSim(page);
  const rows = await openHistory(page);
  await page.mouse.move(5, 400);
  await expect.poll(() => opacity(rows.nth(0))).toBe(1);
  expect(await opacity(rows.nth(3))).toBe(0);
  await rows.nth(3).hover();
  await expect.poll(() => opacity(rows.nth(3))).toBe(1);
  await expect.poll(() => opacity(rows.nth(0))).toBe(0);
  await expect(rows.nth(3).getByRole('button')).toHaveText(['Aç', 'Karşılaştır']);
  await expect(rows.nth(0).getByRole('button')).toHaveText(['Aç']); // another specimen
  await expect(rows.nth(3)).toContainText('4 durum · 3 tamam · d taraması · ters çözüm var');
});

test('an empty list says so, but not before the answer is here', async ({ page }) => {
  let release!: () => void;
  const held = new Promise<void>((r) => { release = r; });
  await page.route('**/api/runs', async (r) => { await held; await r.fulfill({ json: [] }); });
  await openSim(page);
  await bar(page).click();
  await expect(drawer(page).getByText('Yükleniyor…')).toBeVisible();
  await expect(drawer(page).getByText(/^Henüz kayıtlı çalışma yok/)).toHaveCount(0);
  release();
  await expect(drawer(page).getByText(/^Henüz kayıtlı çalışma yok/)).toBeVisible();
});

test('it slides in, except with reduced motion', async ({ page }) => {
  await listed(page, 3);
  await openSim(page);
  const long = () => drawer(page).evaluate((e) => parseFloat(getComputedStyle(e).animationDuration));
  await bar(page).click();
  expect(await long()).toBeGreaterThan(0.1);
  await closeHistory(page);
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await bar(page).click();
  expect(await long()).toBeLessThan(0.01);
});

test('50 runs scroll under the heading; nothing is cut or faint: both languages and themes, 1700 to 900 px', async ({ page }) => {
  await listed(page, 50);
  await openSim(page);
  await openHistory(page);
  await still(page);
  for (const lang of ['TR', 'EN']) {
    await page.getByRole('button', { name: lang, exact: true }).click();
    for (const width of [900, 1000, 1100, 1360, 1700]) for (const height of [765, 950]) {
      await page.setViewportSize({ width, height });
      const at = await drawer(page).evaluate((e) => {
        const r = (x: Element) => x.getBoundingClientRect(), box = r(e), list = e.querySelector('ul')!, head = r(e.querySelector('h2')!);
        list.scrollTop = list.scrollHeight;
        const last = r(list.lastElementChild!), after = r(e.querySelector('h2')!);
        const out = [...e.querySelectorAll('h2, p, b, span, button, svg')].filter((x) => r(x).width && (r(x).left < box.left || r(x).right > innerWidth - 10)).map((x) => x.textContent);
        const hit = [...list.children].some((li) => r(li.querySelector('.what')!).right > r(li.querySelector('.acts')!).left + 1);
        list.scrollTop = 0;
        const words = [...document.querySelectorAll('header.bar .hist, header.bar .lang, header.bar > :last-child')].map(r);
        return { still: head.top === after.top && head.top >= r(document.querySelector('header.bar')!).bottom, scrolls: list.scrollHeight > list.clientHeight + 1000,
          end: last.bottom <= innerHeight, out, hit, status: r(document.querySelector('header.bar .say')!).right <= box.left,
          over: words.every((w) => w.left >= box.left && w.right <= innerWidth), wide: document.documentElement.scrollWidth };
      });
      expect(at, `${lang} ${width}x${height}`).toEqual({ still: true, scrolls: true, end: true, out: [], hit: false, status: true, over: true, wide: width });
    }
  }
  await page.getByRole('button', { name: 'TR', exact: true }).click();
  await drawer(page).getByRole('button', { name: /^Karşılaştır/ }).first().evaluate((e) => e.classList.add('on')); // the marked button too
  for (let i = 0; i < 2; i++) {
    await page.getByRole('button', { name: /temaya geç/ }).click();
    await page.waitForTimeout(300);
    const low = await drawer(page).evaluate((e) => {
      const rgb = (c: string) => { const x = document.createElement('canvas').getContext('2d')!; x.fillStyle = c; x.fillRect(0, 0, 1, 1); return [...x.getImageData(0, 0, 1, 1).data].slice(0, 3); };
      const lum = (c: string) => { const [r, g, b] = rgb(c).map((v) => { const s = v / 255; return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
      const ratio = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
      const ground = getComputedStyle(e).backgroundColor, bad: string[] = [];
      let seen = 0;
      for (const x of e.querySelectorAll('h2, p, b, .what span, button')) {
        const s = getComputedStyle(x), own = s.backgroundColor === 'rgba(0, 0, 0, 0)' ? ground : s.backgroundColor;
        seen++;
        if (ratio(s.color, own) < 4.5) bad.push(`text ${x.textContent}`);
        if (x.matches('button') && ratio(s.borderTopColor, ground) < 3) bad.push(`edge ${x.textContent}`);
      }
      for (const x of e.querySelectorAll('.shape')) if (ratio(getComputedStyle(x).color, ground) < 3) bad.push('shape');
      return { bad, seen: seen > 150 };
    });
    expect(low).toEqual({ bad: [], seen: true });
  }
});
