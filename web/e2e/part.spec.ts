import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test, expect, type Page } from '@playwright/test';
import { PYTHON, slow } from './server';
import { goButton, openHistory, openMat } from './steps';

// Kendi parçan: a STEP file is opened, held, loaded and solved (Gmsh is real, ANSYS is not).
let dir: string, step: string;
test.beforeAll(() => {
  dir = mkdtempSync(join(tmpdir(), 'simlink-part-'));
  step = join(dir, 'braket.step');
  execFileSync(PYTHON, ['../tests/parts.py', 'bracket', step]);
});
test.afterAll(() => rmSync(dir, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 }));
test.beforeEach(() => { test.setTimeout(45_000 * slow); });
test.afterEach(async ({ page, request }, info) => {
  if (info.status !== info.expectedStatus) console.log('on the page:', await own(page).innerText().catch(() => 'nothing'), '\n','the solve at that moment:', (await (await request.get('/api/part/run')).text()).slice(0, 1500));
  // a solve that a failed test left behind would refuse every file of the next one
  await request.post('/api/part/stop');
  await expect.poll(async () => ['ANSYS açılıyor', 'çözülüyor'].includes((await (await request.get('/api/part/run')).json()).state), { timeout: 20_000 * slow }).toBe(false);
  await request.put('/api/settings', { data: { step: 'mat', bay: 'ready', theme: 'light', lang: 'tr' } });
});

const bay = (page: Page, name: string) => page.getByRole('button', { name, exact: true });
const own = (page: Page) => page.locator('.own');
const solve = (page: Page) => own(page).getByRole('button', { name: 'Çöz', exact: true });
const part = (page: Page) => page.getByRole('group', { name: /^Parça(?!lar$)/ });

async function start(page: Page): Promise<void> {
  await page.request.put('/api/settings', { data: { step: 'sim', bay: 'own' } });
  await page.goto('/');
  await expect(page.getByRole('group', { name: 'Neyi çözeceksin' }).or(part(page))).toBeVisible();
  if (await part(page).isVisible()) await page.getByRole('button', { name: 'Simülasyon' }).click();
}
async function open(page: Page): Promise<void> {
  await start(page);
  await page.getByTestId('step-file').setInputFiles(step);
  await expect(own(page).locator('.about')).toHaveText(/^braket\.step · 70 × 50 × 70 mm/, { timeout: 10_000 * slow }); // the first file waits for Gmsh to be loaded
}
/** by the keyboard: the faces come one after the other */
async function choose(page: Page, tool: 'Sabitle' | 'Yük uygula', name: string): Promise<void> {
  await own(page).getByRole('button', { name: tool, exact: true }).click();
  await part(page).focus();
  for (let i = 0; i < 25; i++) {
    await page.keyboard.press('ArrowDown');
    if ((await own(page).locator('.hidden').textContent()) === name) {
      await page.keyboard.press('Enter');
      return;
    }
  }
  throw new Error(`no face ${name}`);
}
/** a point where the part is, not the gap of the L: a face is lit there */
async function onPart(page: Page, b: { x: number; y: number; width: number; height: number }): Promise<{ x: number; y: number }> {
  for (let i = 3; i < 12; i++) {
    const at = { x: b.x + (b.width * i) / 14, y: b.y + b.height / 2 };
    await page.mouse.move(at.x, at.y);
    await page.waitForTimeout(60);
    if (await own(page).locator('.hidden').textContent()) return at;
  }
  throw new Error('the part is not on the screen');
}
/** a slow computer needs longer than a fixed wait until a thrown part has stopped: it has when the same faces lie under the same nine points twice */
async function standsStill(page: Page, b: { x: number; y: number; width: number; height: number }): Promise<void> {
  const seen = async (): Promise<string> => {
    const names: string[] = [];
    for (let i = 3; i < 12; i++) {
      await page.mouse.move(b.x + (b.width * i) / 14, b.y + b.height / 2);
      await page.waitForTimeout(60);
      names.push((await own(page).locator('.hidden').textContent()) ?? '');
    }
    return names.join('|');
  };
  let was = await seen();
  await expect.poll(async () => { const now = await seen(), same = now === was; was = now; return same; }, { timeout: 20_000 }).toBe(true);
}
async function material(page: Page, name: string): Promise<void> {
  await own(page).getByRole('button', { name: /^Malzeme/ }).click();
  await expect(own(page).getByRole('heading', { name: 'Malzeme' })).toBeFocused();
  await own(page).getByRole('button', { name, exact: true }).click();
  await own(page).getByRole('button', { name: 'Bunu kullan' }).click();
}
async function solved(page: Page): Promise<void> {
  await open(page);
  await material(page, 'Al 6061-T6');
  await choose(page, 'Sabitle', 'Düz yüzey 70 × 50 mm');
  await choose(page, 'Yük uygula', 'Delik Ø12 mm');
  await solve(page).click();
  await expect(own(page).getByRole('heading', { name: 'Kendi parçan' })).toBeFocused({ timeout: 20_000 * slow });
  await expect(page.getByRole('img', { name: /^Renk ölçeği/ })).toBeVisible({ timeout: 20_000 * slow });
}

test('the heading, the tools and Çöz stand still while faces are chosen, also in a low window', async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 580 });
  await open(page);
  await material(page, 'Al 6061-T6');
  const tops = () => own(page).evaluate((el) => ['.panel h2', '.tools', '.wide'].map((s) => Math.round(el.querySelector(s)!.getBoundingClientRect().top)));
  await expect(own(page).locator('.tools')).toBeVisible();
  const before = await tops();
  expect(before[2] + 50).toBeLessThanOrEqual(580);
  await choose(page, 'Sabitle', 'Düz yüzey 70 × 50 mm');
  await choose(page, 'Yük uygula', 'Delik Ø12 mm');
  await expect(own(page).locator('li:not(.weight)')).toHaveCount(2);
  expect(await tops()).toEqual(before);
  const list = own(page).locator('.choices ul');
  expect(await list.evaluate((el) => el.scrollTop)).toBeGreaterThan(0); // the load just chosen has come into sight
  await expect(own(page).getByRole('textbox', { name: /büyüklük/ })).toBeInViewport();
});

test('a part is opened, held, loaded, solved, changed and opened again from Geçmiş', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  await open(page);
  await expect(solve(page)).toBeDisabled();
  await expect(own(page).getByText('Önce malzemeyi gir.')).toBeVisible();
  await material(page, 'Al 6061-T6');
  await expect(own(page).locator('.about')).toContainText('138 g'); // 51 264 mm³ by hand × 2.7 g/cm³
  await choose(page, 'Sabitle', 'Düz yüzey 70 × 50 mm');
  await expect(own(page).getByText('Şimdi bir yüzeye yük uygula.')).toBeVisible();
  await choose(page, 'Yük uygula', 'Delik Ø12 mm');
  await expect(own(page).getByText('500 N')).toBeVisible();
  const amount = own(page).getByRole('textbox', { name: /büyüklük/ });
  await amount.fill('0');
  await expect(solve(page)).toBeDisabled();
  await amount.fill('750');
  await solve(page).click();
  await expect(page.getByRole('img', { name: /^Renk ölçeği/ })).toBeVisible({ timeout: 20_000 * slow });
  await expect(own(page).locator('.verdict')).not.toBeEmpty();
  await expect(own(page).locator('.nums')).toContainText('MPa');
  await expect(own(page).locator('.tags .pin').last()).toHaveText(/MPa$/);
  await expect(own(page).getByRole('slider')).toHaveValue('100'); // the load is on: from here only a hand moves the part
  for (const kind of ['fix', 'load']) await expect(own(page).locator(`.tags span.${kind}`)).toBeVisible(); // also under the full load
  const spot = async () => { await page.waitForTimeout(150 * slow); return (await own(page).locator('.tags .pin').last().boundingBox())!.x; };
  const rest = await spot(), { width: W, height: H } = page.viewportSize()!;
  await page.mouse.move(W * 0.35, H * 0.5);
  await page.mouse.down();
  await page.mouse.move(W * 0.35 + 30, H * 0.5, { steps: 3 });
  await page.mouse.up();
  const left = await spot();
  expect(Math.abs(left - rest)).toBeGreaterThan(2);
  expect(Math.abs((await spot()) - left)).toBeLessThan(0.5); // it stays where it was let go
  await own(page).getByRole('button', { name: 'Yer değiştirme', exact: true }).click();
  await expect(own(page).locator('.tags span.pin')).toHaveText(/mm$/);
  await own(page).getByRole('slider').fill('0');
  await expect(own(page).locator('.tags span.pin')).toBeHidden();
  await expect(own(page).locator('.tags span.load')).toBeVisible();
  await own(page).getByRole('button', { name: /^Ağ/ }).click();
  await expect(own(page).locator('tbody tr').first()).toContainText('1. ağ');
  await page.keyboard.press('Escape');
  await page.keyboard.press('Escape');
  await expect(amount).toHaveValue('750');
  await amount.fill('800');
  await expect(own(page).getByRole('button', { name: 'Sonuç ›' })).toHaveCount(0); // that result is of another load
  await page.keyboard.press('Tab');

  const row = (await openHistory(page)).first();
  await expect(row).toContainText('Kendi parçan');
  await expect(row).toContainText('braket.step');
  await expect(row.getByRole('button', { name: 'Karşılaştır' })).toHaveCount(0);
  await expect(row.getByRole('button', { name: 'Aç' })).toBeEnabled(); // the load was changed, so this run is not what is open
  await page.getByRole('button', { name: 'Simülasyon' }).click();
  await bay(page, 'Hazır numuneler').click();
  await (await openHistory(page)).first().getByRole('button', { name: 'Aç' }).click();
  await expect(page.getByRole('img', { name: /^Renk ölçeği/ })).toBeVisible({ timeout: 10_000 * slow });
  await expect(own(page).getByText(/Eski çalışma açık/)).toBeVisible();
  await own(page).getByRole('button', { name: '‹ Yüzeyler' }).click();
  await expect(amount).toHaveValue('750');
  expect(errors).toEqual([]);
});

test('only the side that is chosen is on the screen', async ({ page }) => {
  await start(page);
  const sides = () => page.evaluate(() => ['.side.left', '.side.right'].map((s) => {
    const r = document.querySelector(s)!.getBoundingClientRect();
    return r.width > 0 && r.right > 1 && r.left < innerWidth - 1;
  }));
  await expect.poll(sides).toEqual([true, false]);
  await expect(page.getByRole('button', { name: 'Delikli plaka' })).toHaveCount(0);
  await bay(page, 'Hazır numuneler').click();
  await expect.poll(sides).toEqual([false, true]);
  await expect(page.getByRole('button', { name: 'STEP dosyası seç' })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Delikli plaka' })).toBeVisible();
  await page.reload(); // the last side comes back
  await expect.poll(sides).toEqual([false, true]);
  await page.getByRole('button', { name: 'Simülasyon' }).click(); // from a specimen that was left open
  await bay(page, 'Kendi parçan').click();
  await expect.poll(sides).toEqual([true, false]);
});

test('a tap picks the face under it, a drag does not, and a file that is no STEP is refused in words', async ({ page }) => {
  await open(page);
  const b = (await part(page).boundingBox())!, x = b.x + b.width / 2, y = b.y + b.height * 0.55;
  await page.waitForTimeout(900); // the part has come to its place
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x + 60, y, { steps: 4 });
  await page.mouse.up();
  await expect(own(page).locator('li:not(.weight)')).toHaveCount(0);
  await page.waitForTimeout(900); // it has stopped turning
  await page.mouse.click(b.x + 8, b.y + 8); // beside the part
  await expect(own(page).locator('li:not(.weight)')).toHaveCount(0);
  await standsStill(page, b);
  const at = await onPart(page, b);
  await page.mouse.click(at.x, at.y);
  await expect(own(page).locator('li:not(.weight)')).toHaveCount(1);
  await page.mouse.click(at.x, at.y);
  await expect(own(page).locator('li:not(.weight)')).toHaveCount(0);
  await page.getByRole('button', { name: '‹ Dosya seç' }).click();
  const bad = join(dir, 'x.step');
  writeFileSync(bad, 'hello');
  await page.getByTestId('step-file').setInputFiles(bad);
  await expect(own(page).getByRole('alert')).toContainText('Bu dosya okunamadı');
  await own(page).getByRole('button', { name: 'Açık parçaya dön' }).click();
  await expect(own(page).locator('.about')).toContainText('braket.step');
});

test('a 3D file that cannot be read is asked for once each time, not without end', async ({ page }) => {
  await solved(page);
  let asked = 0;
  await page.route('**/api/part/scene**', (r) => { asked++; return r.fulfill({ status: 500, json: { error: { message: 'x', field: 'part' } } }); });
  await page.reload();
  await expect(own(page).getByText('3D sonuç açılamadı.')).toBeVisible();
  await own(page).locator('.row-link').click();
  await page.keyboard.press('Escape');
  await expect(own(page).getByText('3D sonuç açılamadı.')).toBeVisible();
  await page.waitForTimeout(500);
  expect(asked).toBeLessThanOrEqual(3);
});

test('a pin with play: what cannot be one is refused, it is solved, kept in Geçmiş, and the turning tools say no', async ({ page }) => {
  await open(page);
  await material(page, 'S235 çeliği');
  await choose(page, 'Sabitle', 'Düz yüzey 70 × 50 mm');
  await choose(page, 'Yük uygula', 'Düz yüzey 50 × 8 mm');
  const play = own(page).getByRole('textbox', { name: /Pim boşluğu/ });
  await expect(play).toHaveCount(0); // only a hole has a pin
  await choose(page, 'Yük uygula', 'Düz yüzey 50 × 8 mm'); // off again
  await choose(page, 'Yük uygula', 'Delik Ø12 mm');
  await expect(play).toHaveValue('');
  await play.fill('2');
  await expect(solve(page)).toBeDisabled();
  await expect(own(page).getByText("Pim boşluğu 0 ile delik çapının %15'i arasında olmalı.")).toBeVisible();
  await play.fill('0,2');
  await solve(page).click();
  await expect(own(page).locator('.nums')).toBeVisible({ timeout: 30_000 * slow });
  const tool = (name: string) => own(page).getByRole('button', { name, exact: true });
  for (const name of ['Canlı dene', 'Kırık dedektifi', '1000 parça']) await expect(tool(name)).toHaveAccessibleDescription('Pim boşluğu varken çalışmaz');
  await expect(tool('Parça doktoru')).toHaveAccessibleDescription('Neresini değiştirsem?');
  await own(page).getByRole('button', { name: '‹ Yüzeyler' }).click();
  await play.fill('0,3');
  await expect(own(page).getByRole('button', { name: 'Sonuç ›' })).toHaveCount(0); // that result is of another pin
  await page.keyboard.press('Tab');
  await (await openHistory(page)).first().getByRole('button', { name: 'Aç' }).click();
  await expect(page.getByRole('img', { name: /^Renk ölçeği/ })).toBeVisible({ timeout: 10_000 * slow });
  await own(page).getByRole('button', { name: '‹ Yüzeyler' }).click();
  await expect(play).toHaveValue('0,2');
  await expect(own(page).getByRole('button', { name: 'Sonuç ›' })).toBeVisible(); // still the same setup
});

test('own weight as the only load, what a pressure comes to, and the report', async ({ page }) => {
  await open(page);
  await material(page, 'S235 çeliği');
  await choose(page, 'Sabitle', 'Düz yüzey 70 × 50 mm');
  await expect(solve(page)).toBeDisabled();
  const weight = own(page).locator('li.weight');
  await weight.getByRole('button', { name: 'Var' }).click();
  await expect(weight.locator('b')).toHaveText(/^Kendi ağırlığı: \d+ g, [\d,]+ N$/);
  await expect(page.locator('span.load')).toHaveText(/^Ağırlık [\d,]+ N$/);
  await expect(solve(page)).toBeEnabled();
  await choose(page, 'Yük uygula', 'Düz yüzey 50 × 8 mm');
  await own(page).getByRole('button', { name: 'MPa', exact: true }).click();
  await expect(own(page).locator('.total')).toHaveText('= 400 N, yaklaşık 40,8 kg');
  await page.reload();
  await expect(weight.getByRole('button', { name: 'Var' })).toHaveAttribute('aria-pressed', 'true');
  await weight.getByRole('button', { name: 'X', exact: true }).click();
  await solve(page).click();
  await expect(own(page).getByRole('heading', { name: 'Kendi parçan' })).toBeFocused({ timeout: 20_000 * slow });
  await page.evaluate(() => { delete (window as { showSaveFilePicker?: unknown }).showSaveFilePicker; });
  const file = page.waitForEvent('download', { timeout: 60_000 * slow });
  await own(page).getByRole('button', { name: 'Raporu kaydet' }).click();
  expect((await file).suggestedFilename()).toMatch(/^simlink_rapor_parca_\d{8}-\d{6}\.(pdf|docx)$/);
  await expect(own(page).getByRole('status').filter({ hasText: 'simlink_rapor_parca' })).toBeVisible();
});

test('beyond yield: offered only there, loaded and let go again, kept in Geçmiş', async ({ page }) => {
  test.setTimeout(90_000 * slow);
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  await solved(page);
  const ask = own(page).getByRole('button', { name: 'Akmadan sonrasını hesapla' });
  await expect(ask).toHaveCount(0);
  const s = (await (await page.request.get('/api/part/run')).json()).rows[0].outputs.s_watch;
  const loaded = async (times: number) => {
    await own(page).getByRole('button', { name: '‹ Yüzeyler' }).click();
    await own(page).getByRole('textbox', { name: /büyüklük/ }).fill(String(Math.round((500 * times * 276) / s)));
    await solve(page).click();
    await expect(own(page).getByText(/^Akma aşıldı/)).toBeVisible({ timeout: 20_000 * slow });
  };
  await loaded(1.3);
  await ask.click();
  await expect(own(page).getByText('Parça yer yer kalıcı şekil değiştiriyor, ama yükü taşıyor.')).toBeVisible({ timeout: 30_000 * slow });
  await expect(own(page).getByRole('heading', { name: 'Kendi parçan' })).toBeFocused();
  await expect(own(page).locator('.nums b')).toHaveText([/^1,\d kat$/, /^[\d,]+ mm$/, /^%[\d,]+$/]);
  await expect(own(page).getByRole('button', { name: 'Kalıcı şekil değişimi' })).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByRole('img', { name: /^Renk ölçeği: 0 ile %/ })).toBeVisible({ timeout: 20_000 * slow });
  const slider = own(page).getByRole('slider', { name: /Yükle, sonra bırak/ });
  await expect(slider).toHaveValue('100');
  await expect(page.locator('span.load')).toHaveCount(1);
  await slider.fill('160');
  await expect(own(page).getByText('%40 yük, bırakılıyor')).toBeVisible();
  await slider.fill('200');
  await expect(own(page).getByText('yük kalktı', { exact: true })).toBeVisible();
  await expect(page.locator('span.load')).toHaveCount(0);
  await own(page).getByRole('button', { name: 'Kalıcı şekil değişimi' }).focus();
  await page.keyboard.press('Escape');
  await expect(own(page).getByText(/^Akma aşıldı/)).toBeVisible();
  await expect(own(page).getByRole('button', { name: 'Kalıcı şekil değişimi' })).toHaveCount(0);
  await own(page).getByRole('button', { name: 'Akmadan sonrasını göster' }).click();
  await expect(slider).toHaveValue('100');

  await loaded(4);
  await ask.click();
  await expect(own(page).getByText(/^Parça bu yükü taşımıyor/)).toBeVisible({ timeout: 30_000 * slow });
  await expect(own(page).getByText('Taşıyabildiği son yük')).toBeVisible();
  await (await openHistory(page)).nth(1).getByRole('button', { name: 'Aç' }).click();
  await own(page).getByRole('button', { name: 'Akmadan sonrasını göster' }).click();
  await expect(own(page).getByText('Parça yer yer kalıcı şekil değiştiriyor, ama yükü taşıyor.')).toBeVisible();
  expect(errors).toEqual([]);
});

test('Canlı dene: solved once, turned by hand, another material, solved like that, kept in Geçmiş', async ({ page }) => {
  test.setTimeout(100_000 * slow);
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await solved(page);
  const button = (name: string | RegExp) => own(page).getByRole('button', { name, exact: true }), nums = own(page).locator('.nums b');
  const [, stress, shift] = await nums.allTextContents();
  await button('Canlı dene').click();
  await expect(own(page).getByText(/bir kez birkaç yönde çözer/)).toBeVisible();
  await button('Başlat').click();
  await expect(own(page).getByRole('button', { name: 'Canlı dene' })).toHaveAccessibleDescription('ANSYS çalışıyor…');
  await expect(own(page).getByRole('heading', { name: 'Canlı dene' })).toBeFocused({ timeout: 30_000 * slow });
  await expect(nums.nth(1)).toHaveText(stress); // the direction it was solved in
  await expect(nums.nth(2)).toHaveText(shift);
  await expect(button('Aşağı')).toHaveAttribute('aria-pressed', 'true');
  await expect(button('Çözülen yön')).toHaveAttribute('aria-pressed', 'true');
  const label = page.locator('span.load');
  await expect(label).toHaveText('500 N');

  // the ball is dragged: the load turns, the part stays as it is turned
  const tag = (await label.boundingBox())!, area = (await part(page).boundingBox())!;
  let ball: { x: number; y: number } | null = null;
  for (let y = tag.y - 70; y < tag.y + 100 && !ball; y += 8) for (let x = tag.x - 50; x < tag.x + 120 && !ball; x += 8) {
    await page.mouse.move(x, y);
    if ((await part(page).evaluate((e) => (e as HTMLElement).style.cursor)) === 'move') ball = { x: x + 8, y: y + 12 };
  }
  await page.mouse.move(ball!.x, ball!.y);
  await page.mouse.down();
  await page.mouse.move(ball!.x - area.width * 0.15, ball!.y + area.height * 0.2, { steps: 8 });
  await page.mouse.up();
  await expect(nums.nth(1)).not.toHaveText(stress);
  await expect(button('Aşağı')).toHaveAttribute('aria-pressed', 'false');
  await expect(own(page).getByText(/^⚠ Hızlı hesap/)).toBeVisible();
  await button('Çözülen yön').click(); // with the load as it was, everything stands where it stood
  await expect.poll(async () => { const b = (await label.boundingBox())!; return Math.hypot(b.x - tag.x, b.y - tag.y); }).toBeLessThan(3);

  await part(page).focus();
  await page.keyboard.press('Shift+ArrowUp');
  await expect(button('Aşağı')).toHaveAttribute('aria-pressed', 'false');
  await button(/^En kötü yön/).click();
  await expect(button(/^En kötü yön/)).toHaveAttribute('aria-pressed', 'true');
  await expect(nums.nth(1)).toHaveText(stress); // the made-up part is worst along Z
  await button(/^En dayanıklı yön/).click();
  const best = parseFloat((await nums.nth(1).textContent())!.replace(',', '.'));
  expect(best).toBeLessThan(0.35 * parseFloat(stress.replace(',', '.')));
  await own(page).getByText('Bütün yönleri renklendir').click();
  await expect(own(page).getByText('Her nokta bir yön: mavi rahat, kırmızı akıyor.')).toBeVisible();
  await expect(button('Alüminyum')).toHaveAttribute('aria-pressed', 'true'); // the group of its own material
  await expect(button(/^Al 7075-T6/)).toBeVisible();
  await expect(button(/^Ti-6Al-4V/)).toHaveCount(0);
  await button('Titanyum').click();
  await button(/^Ti-6Al-4V/).click();
  await button('Çelik').click();
  await expect(button(/^S355 çeliği/)).toBeVisible();
  await expect(button(/^Ti-6Al-4V/)).toHaveAttribute('aria-pressed', 'true');
  await own(page).getByRole('textbox', { name: 'Yük (N)' }).fill('750');
  await expect(label).toHaveText('750 N');
  await own(page).getByRole('button', { name: 'Yer değiştirme' }).click();
  await expect(page.getByRole('img', { name: /^Renk ölçeği/ })).toBeVisible();

  const left = (await nums.nth(1).textContent())!;
  await button('Bu hâliyle ANSYS’te çöz').click();
  await expect(own(page).getByRole('heading', { name: 'Kendi parçan' })).toBeFocused();
  await expect(own(page).getByText(/^Dayanıyor/)).toBeVisible({ timeout: 30_000 * slow });
  const run = await (await page.request.get('/api/part/run')).json();
  expect(run.part.setup.loads[0]).toMatchObject({ value: 750, dir: 'X' }); // the easiest one of the made-up part, either way round
  expect(run.part.setup.material.name).toBe('Ti-6Al-4V');
  await (await openHistory(page)).nth(1).getByRole('button', { name: 'Aç' }).click();
  await button('Canlı dene').click(); // there at once
  await expect(own(page).getByRole('heading', { name: 'Canlı dene' })).toBeFocused();
  await expect(nums.nth(1)).toHaveText(left); // as it was left
  await page.keyboard.press('Escape');
  await expect(own(page).getByRole('heading', { name: 'Kendi parçan' })).toBeFocused();
  await button('‹ Yüzeyler').click();
  await button('Var').click();
  await expect(own(page).getByRole('button', { name: 'Sonuç ›' })).toHaveCount(0);
  expect(errors).toEqual([]);
});

test('Kırık dedektifi: the broken place is marked, the direction that explains it is found, solved like that', async ({ page }) => {
  test.setTimeout(100_000 * slow);
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await solved(page);
  const button = (name: string | RegExp) => own(page).getByRole('button', { name, exact: true }), nums = own(page).locator('.nums b'), who = own(page).locator('.who');
  await button('Kırık dedektifi').click();
  await button('Başlat').click(); // solves the three directions, then opens this and not Canlı dene
  await expect(own(page).getByRole('heading', { name: 'Kırık dedektifi' })).toBeFocused({ timeout: 30_000 * slow });
  await expect(own(page).getByText('Parçan nereden kırıldıysa oraya dokun.')).toBeVisible();
  await button('Canlı dene').click(); // from one tool to the next
  await expect(own(page).getByRole('heading', { name: 'Canlı dene' })).toBeFocused();
  await button('Kırık dedektifi').click();
  await expect(own(page).getByText('Parçan nereden kırıldıysa oraya dokun.')).toBeVisible();
  await expect(nums).toHaveCount(0);

  await own(page).locator('.pills button').first().click(); // a place that is the weakest one in some direction
  await expect(nums.first()).toHaveText('%100');
  await expect(own(page).locator('.verdict')).toHaveText(/^Burayı en çok zorlayan yük yönü: /);
  await expect(who.first()).toHaveAttribute('aria-pressed', 'true');
  for (const q of await own(page).locator('.pills button').all()) { await q.click(); await expect(page.locator('span.crack')).toBeVisible(); } // the part turns there, also from behind
  await own(page).locator('.pills button').first().click();
  await expect(page.locator('span.crack')).toHaveText('Kırık');
  await expect(page.locator('span.load')).toHaveText(`${await nums.nth(1).textContent()}`);

  await part(page).focus();
  await page.keyboard.press('Shift+ArrowRight');
  await expect(own(page).locator('.who.on')).toHaveCount(0); // turned by hand
  await who.first().click();
  await expect(who.first()).toHaveAttribute('aria-pressed', 'true');
  await own(page).getByText('Uyan bütün yönleri göster').click();
  await own(page).getByText('Beklenen çatlak çizgisi').click();
  await expect(own(page).getByText(/^Turuncu noktalar/)).toHaveCount(0);

  // the place is tapped on the part itself
  await button('Kırığı baştan işaretle').click();
  await expect(nums).toHaveCount(0);
  await expect(page.locator('span.crack')).toHaveCount(0);
  const area = (await part(page).boundingBox())!;
  for (let y = 0.3; y < 0.75 && !(await nums.count()); y += 0.06) for (let x = 0.35; x < 0.7 && !(await nums.count()); x += 0.07) await page.mouse.click(area.x + x * area.width, area.y + y * area.height);
  await expect(nums.first()).toHaveText(/^%\d+$/);

  await own(page).locator('.pills button').first().click();
  const force = parseFloat((await nums.nth(1).textContent())!.replace(/\./g, '').replace(',', '.'));
  await button('Bu yükü ANSYS’te çöz').click();
  await expect(own(page).getByRole('heading', { name: 'Kendi parçan' })).toBeFocused();
  await expect(own(page).locator('.nums')).toBeVisible({ timeout: 30_000 * slow });
  const run = await (await page.request.get('/api/part/run')).json();
  expect(Math.abs(run.part.setup.loads[0].value / force - 1)).toBeLessThan(0.01);
  await (await openHistory(page)).nth(1).getByRole('button', { name: 'Aç' }).click();
  await button('Kırık dedektifi').click(); // there at once
  await expect(own(page).getByRole('heading', { name: 'Kırık dedektifi' })).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(own(page).getByRole('heading', { name: 'Kendi parçan' })).toBeFocused();
  expect(errors).toEqual([]);
});

test('1000 parça: counted at once, the sizes solved, a part picked, still there after a reload', async ({ page }) => {
  test.setTimeout(160_000 * slow); // eight real meshes for the sizes
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await solved(page);
  const button = (name: string | RegExp) => own(page).getByRole('button', { name, exact: true }), big = own(page).locator('.big b'), slide = (name: RegExp) => own(page).getByRole('slider', { name });
  const count = async () => Number((await big.textContent())!.replace('.', '')), put = (name: RegExp, v: number) => slide(name).evaluate((e: HTMLInputElement, q) => { e.value = String(q); e.dispatchEvent(new Event('input', { bubbles: true })); }, v);
  await button('1000 parça').click();
  await expect(own(page).getByRole('heading', { name: '1000 parça', level: 2 })).toBeFocused();
  await expect(slide(/^Yük/)).toHaveAttribute('aria-valuetext', '500 N'); // the load as it was entered
  await expect(page.locator('.tags')).toHaveCSS('display', 'none'); // nothing of the single part lies over the field

  const end = Number(await slide(/^Yük/).getAttribute('max'));
  await put(/^Yük/, 0.9 * end); // more than the part as drawn carries
  const many = await count();
  expect(many).toBeGreaterThan(500);
  await expect(own(page).getByText('Çizimdeki parça bile dayanmıyor: önce yükü azalt ya da parçayı güçlendir.')).toBeVisible();
  await button(/^Yükü .* yap: ortalama 1000 parçadan en çok 1’i dayanmaz/).click();
  expect(await count()).toBeLessThan(6);
  await expect(own(page).getByText(/^Çizimdeki parçada güvenlik 1,\d+/)).toBeVisible();
  await put(/^Malzemenin/, 0);
  await put(/^Gelen/, 0);
  expect(await count()).toBe(0); // all the same, and the one as drawn holds
  await expect(own(page).locator('.why')).toHaveCount(0);
  await put(/^Gelen/, 20);
  await put(/^Malzemenin/, 12);
  await expect(own(page).locator('.why > div')).toHaveCount(2);

  await button('Ölçü farkını da kat').click();
  await expect(slide(/^Parçanın ölçüleri/)).toBeVisible({ timeout: 100_000 * slow });
  await expect(own(page).getByRole('heading', { name: '1000 parça', level: 2 })).toBeVisible(); // it stayed here
  await expect(own(page).locator('.why > div')).toHaveCount(3);
  await expect(own(page).getByText(/^Şu ölçülerin etkisini ANSYS hesapladı: .+ En çok etkileyen: /)).toBeVisible();

  await put(/^Yük/, 0.6 * end);
  await button('Dayanmayan bir parçayı göster').click();
  await expect(page.locator('.tip')).toContainText(/^\d+\. parça dayanmadı/);
  await button('Yeni 1000 parça üret').click();
  await expect(page.locator('.tip')).toHaveCount(0);
  const field = page.locator('.crowd'), at = (await field.boundingBox())!;
  await field.click({ position: { x: at.width / 2, y: at.height / 2 } });
  await expect(page.locator('.tip')).toContainText(/^\d+\. parça (sağlam|dayanmadı)Gelen yük [\d.,]+ N/);
  const before = await field.locator('canvas').screenshot();
  await field.focus();
  await page.keyboard.press('ArrowRight');
  await page.waitForTimeout(150 * slow);
  expect((await field.locator('canvas').screenshot()).equals(before)).toBe(false); // turned

  await page.keyboard.press('Escape');
  await expect(own(page).getByRole('heading', { name: 'Kendi parçan' })).toBeFocused();
  await expect(page.locator('.tags')).not.toHaveCSS('display', 'none');
  await page.reload();
  await button('1000 parça').click();
  await expect(slide(/^Parçanın ölçüleri/)).toBeVisible(); // the sizes are not solved again
  expect(errors).toEqual([]);
});

test('1000 parça without 3D still counts', async ({ page }) => {
  await page.addInitScript(() => {
    const real = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, kind: string, ...rest: unknown[]) { return this.closest('.crowd') ? null : (real as (...a: unknown[]) => unknown).call(this, kind, ...rest); } as typeof real;
  });
  await solved(page);
  await own(page).getByRole('button', { name: '1000 parça', exact: true }).click();
  await expect(page.getByText('3D görüntü bu ekranda çizilemiyor. Sayılar yine doğru.')).toBeVisible();
  await expect(own(page).locator('.big b')).toHaveText(/^\d+$/);
});

test('Parça doktoru: tries changes, shows before and after, puts one on the part, kept in Geçmiş', async ({ page }) => {
  test.setTimeout(150_000 * slow);
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await solved(page);
  const button = (name: string | RegExp) => own(page).getByRole('button', { name, exact: true }), nums = own(page).locator('.nums b');
  const factor = (await nums.nth(0).textContent())!;
  await button('Parça doktoru').click();
  await button('Başlat').click();
  await expect(own(page).getByText(/değişiklik çözülüyor, toplam/)).toBeVisible({ timeout: 20_000 * slow });
  await expect(own(page).getByRole('heading', { name: 'Parça doktoru' })).toBeFocused({ timeout: 90_000 * slow });
  await expect(own(page).getByText(/^Zayıf yer: /)).toBeVisible();

  // one that is open: both drawings with their sizes, and the label on the part
  const rows = own(page).locator('.row'), open = own(page).locator('.row.on');
  await button('Hafiflet').click();
  await own(page).getByRole('slider', { name: /En düşük güvenlik/ }).fill('1.1');
  await expect(open).toHaveCount(1);
  await expect(own(page).getByRole('img', { name: /^Eski hâli: / })).toBeVisible();
  await expect(own(page).getByRole('img', { name: /^Yeni hâli: / }).locator('text').first()).toBeVisible();
  await expect(page.locator('.tags span.chg').first()).toHaveText(/ → /);
  const sum = await open.locator('.what span').textContent();
  await button('Eski gerilme').click();
  await expect(nums.nth(0)).toHaveText(factor);
  await expect(page.getByRole('img', { name: /^Renk ölçeği/ })).toBeVisible();
  await expect(page.locator('.tags span.chg')).toHaveCount(0);
  await button('Yeni gerilme').click();
  await expect(nums.nth(0)).toHaveText((await open.locator('.f').textContent())!.replace('≈ ', ''));
  if (await rows.count() > 1) { // another row: back to the change
    await rows.nth(1).click();
    await expect(button('Değişiklik')).toHaveAttribute('aria-pressed', 'true');
    await rows.nth(0).click();
    await expect(open.locator('.what span')).toHaveText(sum!);
  }

  await button('Bu değişikliği uygula').click();
  await expect(own(page).getByRole('heading', { name: 'Ölçüler' })).toBeVisible();
  await expect(own(page).getByText(/ → |mm (dışarı|içeri)/).first()).toBeVisible({ timeout: 15_000 * slow });

  await (await openHistory(page)).nth(0).getByRole('button', { name: 'Aç' }).click();
  await button('Parça doktoru').click(); // there at once
  await expect(own(page).getByRole('heading', { name: 'Parça doktoru' })).toBeFocused();
  await expect(rows.first()).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(own(page).getByRole('heading', { name: 'Kendi parçan' })).toBeFocused();
  expect(errors).toEqual([]);
});

test('a tool that cannot be used stays and says why', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await open(page);
  await material(page, 'S235 çeliği');
  await choose(page, 'Sabitle', 'Düz yüzey 70 × 50 mm');
  await choose(page, 'Yük uygula', 'Düz yüzey 50 × 8 mm');
  await own(page).locator('.weight button').nth(1).click();
  await solve(page).click();
  await expect(own(page).locator('.nums')).toBeVisible({ timeout: 30_000 * slow });
  const tool = (name: string) => own(page).getByRole('button', { name, exact: true });
  for (const name of ['Canlı dene', 'Kırık dedektifi', '1000 parça']) await expect(tool(name)).toHaveAccessibleDescription('Kendi ağırlığı açıkken çalışmaz');
  await expect(tool('Parça doktoru')).toHaveAccessibleDescription('Neresini değiştirsem?');
  await tool('1000 parça').click();
  await expect(own(page).getByRole('heading', { name: '1000 parça', level: 2 })).toBeFocused();
  await tool('Kırık dedektifi').click();
  await expect(own(page).getByRole('heading', { name: 'Kırık dedektifi' })).toBeFocused();
  await expect(tool('Başlat')).toHaveCount(0);
  await tool('Yükleri düzenle').click();
  await expect(solve(page)).toBeVisible();
  await expect(tool('Kırık dedektifi')).toHaveCount(0); // only over a solved part
});

test('what was chosen is still there after a reload, and the solve can be stopped', async ({ page }) => {
  await open(page);
  await material(page, 'S235 çeliği');
  await choose(page, 'Sabitle', 'Düz yüzey 70 × 50 mm');
  await choose(page, 'Yük uygula', 'Düz yüzey 50 × 8 mm');
  const before = await own(page).locator('li b').allTextContents();
  await page.reload();
  await expect(own(page).locator('li b').first()).toBeVisible();
  const text = await own(page).locator('li b').allTextContents();
  expect(text).toEqual(before);
  await solve(page).click();
  await own(page).getByRole('button', { name: 'Durdur' }).click();
  await expect(solve(page)).toBeEnabled({ timeout: 15_000 * slow });
});

for (const [name, size, theme, lang] of [['wide', { width: 1400, height: 860 }, 'dark', 'tr'], ['narrow', { width: 390, height: 780 }, 'dark', 'en'], ['low', { width: 1100, height: 640 }, 'light', 'en']] as const) {
  test(`nothing sticks out or is cut: ${name}`, async ({ page }) => {
    test.setTimeout(110_000 * slow);
      await page.setViewportSize(size);
    const fits = async (where: string) => {
      const wrong = await page.evaluate(() => [...document.querySelectorAll<HTMLElement>('.own :is(h2, p, b, small, button, input, label, table, li)')].filter((e) => {
        const r = e.getBoundingClientRect();
        return r.width && !e.closest('.scroll, .hidden') && !e.matches('.file') && (r.left < -1 || r.right > innerWidth + 1 || e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).display !== 'inline');
      }).map((e) => `${e.tagName} ${e.textContent?.slice(0, 40)}`));
      expect(wrong, where).toEqual([]);
    };
    await start(page);
    await fits('pick');
    await solved(page);
    await page.request.put('/api/settings', { data: { theme, lang } });
    await page.reload();
    await expect(own(page).locator('.nums')).toBeVisible();
    await fits('result');
    await own(page).getByRole('button', { name: /^(1000 parça|1000 parts)$/ }).click();
    await fits('1000 parts');
    await own(page).getByRole('button', { name: /^(Ölçü farkını da kat|Include differences in size)$/ }).click();
    await expect(own(page).locator('#many-t')).toBeVisible({ timeout: 60_000 * slow });
    await own(page).locator('#many-load').press('End');
    await own(page).getByRole('button', { name: /^(Dayanmayan bir parçayı göster|Show a part that does not hold)$/ }).click();
    const tip = (await page.locator('.tip').boundingBox())!;
    expect(tip.x >= 0 && tip.x + tip.width <= size.width && tip.y >= 0 && tip.y + tip.height <= size.height).toBe(true);
    await fits('1000 parts, with sizes');
    await page.keyboard.press('Escape');
    await own(page).getByRole('button', { name: /^(Kırık dedektifi|Broken part detective)$/ }).click();
    await fits('detective, not started');
    await own(page).getByRole('button', { name: /^(Başlat|Start)$/ }).click();
    await expect(own(page).locator('.pills button').first()).toBeVisible({ timeout: 30_000 * slow });
    await fits('detective');
    await own(page).locator('.pills button').first().click();
    await expect(own(page).locator('.who').first()).toBeVisible();
    await expect(page.locator('span.crack')).toBeVisible();
    await fits('detective, marked');
    await page.keyboard.press('Escape');
    await own(page).locator('.row-link').click();
    await fits('mesh');
    await page.keyboard.press('Escape');
    await page.keyboard.press('Escape');
    await fits('setup');
    await own(page).locator('.weight button').nth(1).click();
    await fits('own weight');
    await own(page).locator('.material').first().click();
    await fits('material');
    await page.keyboard.press('Escape');
    await own(page).locator('.material').nth(1).click();
    await expect(own(page).getByText(/turuncu kenar|orange edge/)).toBeVisible();
    await fits('sizes');
  });
}

test('Malzeme → Simülasyona geç: Kendi parçan opens, and the part has the tested material', async ({ page }) => {
  await openMat(page);
  await page.getByRole('button', { name: 'Örnek veriyle dene' }).click();
  await expect(goButton(page)).toBeEnabled({ timeout: 5000 * slow });
  await goButton(page).click();
  await expect(own(page).getByRole('heading', { name: 'Kendi parçan' })).toBeVisible();
  await expect(bay(page, 'Kendi parçan')).toHaveAttribute('aria-pressed', 'true');
  await expect(own(page).getByRole('button', { name: 'STEP dosyası seç' })).toBeVisible();
  await page.getByTestId('step-file').setInputFiles(step);
  await expect(own(page).locator('.material').first()).toContainText('Çekme testim', { timeout: 10_000 * slow });
  await own(page).locator('.material').first().click();
  await own(page).getByRole('button', { name: '316L paslanmaz', exact: true }).click();
  await expect(own(page).getByText('Tavlanmış çubuk. En düşük akma değeri, kaynak: thyssenkrupp (1.4404). Malzemenin belgesi varsa oradaki sayıları yaz.')).toBeVisible();
  await expect(own(page).getByRole('textbox', { name: 'Akma gerilmesi (MPa)' })).toHaveValue('200');
  await own(page).getByRole('button', { name: 'Çekme testim', exact: true }).click();
  await expect(own(page).getByText('Önce Malzeme adımında test dosyanı yükle.')).toHaveCount(0);
  await own(page).getByRole('button', { name: 'Bunu kullan' }).click();
  await bay(page, '‹ Dosya seç').click();
  await bay(page, 'Hazır numuneler').click(); // the specimens have it too
  await page.getByRole('button', { name: 'Bunu incele' }).click();
  await expect(page.locator('.sim .summary .vals')).toContainText('GPa');
});
