import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { expect, type Page } from '@playwright/test';
import { fresh as test, PYTHON, slow } from './server'; // a server of its own: the next file would find its solved part


// Yardımcı: the account and its answers are stand-ins (webapi/fake.py, FakeChatGPT); the part is real, ANSYS is not.
let dir: string, step: string;
test.beforeAll(() => {
  dir = mkdtempSync(join(tmpdir(), 'simlink-helper-'));
  step = join(dir, 'braket.step');
  execFileSync(PYTHON, ['../tests/parts.py', 'bracket', step]);
});
test.afterAll(() => rmSync(dir, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 }));
const PLAIN = { step: 'mat', bay: 'ready', theme: 'light', lang: 'tr', ai: 'on', ai_who: 'chatgpt' };
const still = (page: Page) => expect.poll(async () => ['ANSYS açılıyor', 'çözülüyor'].includes((await (await page.request.get('/api/part/run')).json()).state), { timeout: 60_000 * slow }).toBe(false);
test.beforeEach(async ({ page }) => {
  await page.request.post('/api/ai/logout', { data: {} });
  await page.request.put('/api/settings', { data: PLAIN });
});
test.afterEach(async ({ page }) => {
  await page.request.post('/api/part/stop');
  await still(page);
  await page.request.post('/api/ai/logout', { data: {} });
  await page.request.put('/api/settings', { data: PLAIN });
});

const box = (page: Page) => page.locator('.help');
const toggle = (page: Page) => page.locator('.toggle');
const last = (page: Page) => box(page).locator('.ai').last();
async function ask(page: Page, text: string): Promise<void> {
  await box(page).getByRole('textbox').fill(text);
  await page.keyboard.press('Enter');
  await expect(last(page)).toHaveAttribute('aria-busy', 'false', { timeout: 10_000 * slow });
}
/** a part that was solved, on its result screen */
async function solved(page: Page, more: Record<string, string> = {}): Promise<void> {
  const view = await (await page.request.post('/api/part/open', { multipart: { file: { name: 'gizli.step', mimeType: 'application/step', buffer: readFileSync(step) } }, timeout: 30_000 * slow })).json();
  const of = (kind: string, d: number) => view.faces.find((f: any) => f.kind === kind && Math.abs(f.dims[0] - d) < 0.01).id;
  const r = await page.request.post('/api/part/run', { data: { id: view.id, material: { E: 68900, nu: 0.33, sy: 276, rho: 2.7, name: 'Al 6061-T6' }, fixed: [of('plane', 70)], loads: [{ face: of('hole', 12), value: 500, unit: 'N', dir: 'Z', sign: -1 }] } });
  expect(r.ok()).toBe(true);
  await still(page);
  await page.request.put('/api/settings', { data: { step: 'sim', bay: 'own', ...more } });
  await page.goto('/');
  await expect(page.locator('.own .nums')).toContainText('MPa');
}
/** what can be pressed and lies under the window or its button; the big things to choose from are only partly under it */
const under = (page: Page) => page.evaluate(() => [...document.querySelectorAll<HTMLElement>('button, input, select, a')].filter((e) => !e.closest('.help, .toggle') && !e.matches('.specimen, .hit') && e.offsetWidth).filter((e) => {
  const clip = e.closest<HTMLElement>('.panel, .pane')?.getBoundingClientRect(), r = e.getBoundingClientRect(), top = Math.max(r.top, clip?.top ?? 0), bottom = Math.min(r.bottom, clip?.bottom ?? innerHeight);
  return bottom - top > 1 && getComputedStyle(e).visibility !== 'hidden' && [...document.querySelectorAll('.help, .toggle')].some((q) => { const a = q.getBoundingClientRect(); return r.left < a.right - 1 && r.right > a.left + 1 && top < a.bottom - 1 && bottom > a.top + 1; });
}).map((e) => e.textContent!.trim() || e.className));

test('signing in, a question, and a load, a material and a plan that change nothing before their button', async ({ page }) => {
  test.setTimeout(150_000 * slow);
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await solved(page);
  const own = page.locator('.own'), stress = (await own.locator('.nums b').first().textContent())!;
  await toggle(page).click();
  await expect(toggle(page)).toHaveAttribute('aria-expanded', 'true');
  await expect(box(page).getByRole('textbox')).toHaveCount(0);
  await box(page).getByRole('button', { name: 'ChatGPT ile giriş yap' }).click();
  await expect(box(page).locator('.lead')).toContainText('Sonuç');

  const sent = page.waitForRequest('**/api/ai/ask');
  await box(page).getByRole('button', { name: 'Bu sonuç ne demek?' }).click();
  const said = (await sent).postData()!;
  expect(said).not.toMatch(/gizli|\.step|[A-Z]:\\/);
  expect(await under(page)).toEqual([]);
  await expect(last(page).locator('mark').first()).toHaveText(/MPa$/);
  expect(await last(page).locator('mark').allTextContents()).toContain(stress);
  await expect(last(page)).toContainText('?'); // a number that is not there is not made up
  await expect(box(page).getByRole('button', { name: 'Peki ya sonra?' })).toBeVisible();

  await ask(page, 'Bu kola 200 kilo asacağım');
  await expect(last(page).locator('.card')).toContainText('1961 N (200 kg)');
  await expect(last(page).locator('.card')).toContainText('Delik Ø12 mm');
  await expect(own.locator('.nums b').first()).toHaveText(stress);

  await ask(page, 'Parçayı hafiflet');
  const card = last(page).locator('.card');
  await expect(card.getByRole('checkbox', { name: 'Delikler değişmesin' })).toBeChecked();
  await card.getByRole('button', { name: 'Azalt' }).click();
  await expect(card.locator('.step b')).toHaveText('1');
  const asked = page.waitForRequest('**/api/part/doctor');
  await card.getByRole('button', { name: 'ANSYS’te dene' }).click();
  expect((await asked).postDataJSON().keep).toEqual(['hole']);
  await expect(card.getByText(/^ANSYS çözüyor: \d+ \/ \d+$/)).toBeVisible({ timeout: 20_000 * slow });
  await expect(card.locator('.way').first()).toBeVisible({ timeout: 90_000 * slow });
  await expect(card.locator('.chg', { hasText: 'Delik' })).toHaveCount(0);
  await expect(own.getByText('Yardımcıya söylediğin şart: Delikler değişmesin.')).toBeVisible();
  await card.locator('.way').first().click();
  await expect(card.locator('.way').first()).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('.tags span.chg').first()).toHaveText(/ → /);
  await card.getByRole('button', { name: 'Seçili değişikliği uygula' }).click();
  await expect(own.getByRole('heading', { name: 'Ölçüler' })).toBeVisible();
  await expect(last(page)).toContainText('Parça bu ölçüye geçti');
  await expect(own.getByText(/ → |mm (dışarı|içeri)/).first()).toBeVisible({ timeout: 15_000 * slow });

  await ask(page, 'Başka malzeme?');
  await last(page).getByRole('button', { name: 'Bu malzemeyi seç' }).click();
  await expect(own.locator('.panel')).toContainText('Ti-6Al-4V');
  await ask(page, '200 kilo');
  await last(page).getByRole('button', { name: 'Yükü böyle gir' }).click();
  await expect(own.getByRole('textbox', { name: /büyüklük/ })).toHaveValue('1961');

  await ask(page, 'bozuk');
  await expect(last(page).getByRole('alert')).toContainText('anlaşılır bir cevap gelmedi');
  await expect(last(page).getByRole('button', { name: 'Yeniden dene' })).toBeVisible();
  await box(page).getByRole('textbox').focus();
  await page.keyboard.press('Escape');
  await expect(box(page)).toHaveCount(0);
  await expect(toggle(page)).toBeFocused();
  await expect(own.getByRole('heading', { name: 'Kendi parçan' })).toBeVisible(); // Escape closed the window only
  expect(errors).toEqual([]);
});

test('off, it asks nothing; the choice stays', async ({ page }) => {
  await page.request.post('/api/ai/login', { data: {} });
  await page.goto('/');
  await toggle(page).click();
  await box(page).getByRole('button', { name: 'Ayarlar' }).click();
  await expect(box(page)).toContainText('Giriş yapıldı');
  await box(page).getByRole('checkbox', { name: /^Yardımcı açık/ }).click();
  await expect(box(page).getByRole('radio')).toHaveCount(0);
  await page.reload();
  await toggle(page).click();
  await expect(box(page)).toContainText('Yardımcı kapalı');
  await expect(box(page).getByRole('textbox')).toHaveCount(0);
  expect((await page.request.post('/api/ai/ask', { data: { question: 'x' } })).status()).toBe(409);
  await box(page).getByRole('button', { name: 'Yardımcıyı aç' }).click();
  await expect(box(page).getByRole('textbox')).toBeVisible();
});

for (const [name, size, theme, lang] of [['wide', { width: 1500, height: 900 }, 'dark', 'tr'], ['tall', { width: 1655, height: 1305 }, 'dark', 'tr'], ['low', { width: 1100, height: 640 }, 'light', 'en'], ['phone', { width: 390, height: 844 }, 'dark', 'en']] as const) {
  test(`covers nothing and is not cut: ${name}`, async ({ page }) => {
    await page.setViewportSize(size);
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await page.request.post('/api/ai/login', { data: {} });
    await solved(page, { theme, lang });
    const phone = size.width < 1000;
    const fits = async (what: string) => {
      await page.waitForTimeout(120 * slow);
      const bad = await page.evaluate(() => [...document.querySelectorAll<HTMLElement>('.help, .help *, .toggle')].filter((e) => {
        const r = e.getBoundingClientRect(), hidden = e.classList.contains('hidden');
        return !hidden && r.width && (r.left < -1 || r.right > innerWidth + 1 || (!e.closest('.log') && (r.top < 0 || r.bottom > innerHeight + 1)) || (e.scrollWidth > e.clientWidth + 1 && !/^(auto|scroll|hidden)$/.test(getComputedStyle(e).overflowX) && getComputedStyle(e).display !== 'inline'));
      }).map((e) => `${e.tagName} ${e.className}: ${e.textContent!.trim().slice(0, 30)}`));
      expect(bad, what).toEqual([]);
      const small = await page.evaluate(() => [...document.querySelectorAll<HTMLElement>('.help button, .toggle')].filter((e) => e.offsetHeight < 44).map((e) => e.textContent!.trim()));
      expect(small, what).toEqual([]);
      if (!phone || await box(page).count() === 0) expect(await under(page), what).toEqual([]); // on a phone the open sheet lies over the menu
    };
    await fits('closed');
    await toggle(page).click();
    await fits('open');
    const menu = page.locator('.own .panel');
    if (!phone) expect((await menu.boundingBox())!.height).toBeGreaterThan(size.height * 0.28); // the menu stays of use
    if (name === 'tall') expect(await menu.evaluate((e) => e.scrollHeight - e.clientHeight)).toBeLessThanOrEqual(1); // all of it is in sight
    for (const q of ['200 kilo', 'hafif', 'malzeme', 'ne demek']) { await ask(page, q); await fits(q); }
    await box(page).getByRole('button', { name: /^(Ayarlar|Settings)$/ }).click();
    await fits('settings');
    await box(page).getByRole('button', { name: /(Sohbet|Talk)$/ }).click();
    if (phone) await toggle(page).click();
    await page.getByRole('button', { name: /^(Simülasyon|Simulation)$/ }).click();
    await fits('file');
    await page.getByRole('button', { name: /^(Hazır numuneler|Ready specimens)$/ }).click();
    await fits('specimens');
    await page.getByRole('button', { name: /^(Malzeme|Material)$/ }).click();
    await fits('Malzeme');
  });
}
