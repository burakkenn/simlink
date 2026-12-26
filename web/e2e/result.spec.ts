import { mkdir, readdir, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { test, expect, type Page } from '@playwright/test';
import { AP50, bigChart, closeHistory, openHistory, openResultRow, openRow, openSim, openTensile, pick, resultFromHistory, sizeBox, tableFromMalzeme, tableRows, toResult, toSizes } from './steps';
import { slow } from './server';

const stage = (page: Page) => page.locator('.stage canvas');
const go = (page: Page) => page.getByRole('button', { name: /^Çöz/ });
const kinds = (page: Page) => page.getByRole('group', { name: 'Görüntü türü' });
const verdict = (page: Page) => page.locator('.sum .verdict');
const scale = (page: Page) => page.getByRole('img', { name: /^Renk ölçeği/ });
const picture = (page: Page) => page.locator('.sim .picture img');
const sceneFile = (page: Page) => page.waitForResponse((r) => r.url().includes('/api/run/scene/'));
const status = async (page: Page) => (await page.request.get('/api/run')).json();

async function solve(page: Page): Promise<void> {
  await go(page).click();
  await expect(page.locator('.sum')).toBeVisible();
  await expect(page.getByText('Bitti', { exact: true })).toBeVisible();
}
/** Every pixel of the stage that is not grey, counted by its colour band: what the result painted on it. */
async function colours(page: Page): Promise<Record<string, number>> {
  await page.waitForTimeout(1700); // the springs come to rest
  const box = (await page.getByRole('group', { name: /^Numuneyi çevir/ }).boundingBox())!;
  const png = (await page.screenshot({ clip: { ...box, height: box.height - 110 } })).toString('base64');
  return page.evaluate(async (data) => {
    const image = await createImageBitmap(await (await fetch(`data:image/png;base64,${data}`)).blob());
    const c = new OffscreenCanvas(image.width, image.height).getContext('2d')!;
    c.drawImage(image, 0, 0);
    const px = c.getImageData(0, 0, image.width, image.height).data, out: Record<string, number> = { all: 0 };
    for (let i = 0; i < px.length; i += 4) {
      const [r, g, b] = [px[i], px[i + 1], px[i + 2]], hi = Math.max(r, g, b), lo = Math.min(r, g, b);
      if (hi - lo < 90) continue; // metal and ground
      out.all++;
      const hue = Math.round((60 * (hi === r ? ((g - b) / (hi - lo) + 6) % 6 : hi === g ? (b - r) / (hi - lo) + 2 : (r - g) / (hi - lo) + 4)) / 30);
      out[hue] = (out[hue] ?? 0) + 1;
    }
    return out;
  }, png);
}
const differs = (a: Record<string, number>, b: Record<string, number>) =>
  [...new Set([...Object.keys(a), ...Object.keys(b)])].filter((k) => k !== 'all').reduce((n, k) => n + Math.abs((a[k] ?? 0) - (b[k] ?? 0)), 0);
/** The last run as the page gets it, changed by `change`. */
const changed = (page: Page, change: (job: any) => void) => page.route('**/api/run', async (r) => {
  if (r.request().method() !== 'GET') return r.continue();
  const answer = await r.fetch(), job = await answer.json();
  if (job.rows?.length) change(job);
  await r.fulfill({ response: answer, json: job });
});
/** The dashed lines run from both axes to the dot. */
async function guided(page: Page): Promise<void> {
  const at = await page.locator('.sum svg').first().evaluate((svg) => {
    const n = (e: Element, a: string) => Number(e.getAttribute(a));
    const dot = svg.querySelector('.dot')!, guide = svg.querySelector<SVGPathElement>('.guide')!, axis = svg.querySelector<SVGPathElement>('.axis')!.getBBox();
    const long = guide.getTotalLength(), from = guide.getPointAtLength(0), to = guide.getPointAtLength(long), box = guide.getBBox();
    return { dot: [n(dot, 'cx'), n(dot, 'cy')], corner: [box.x + box.width, box.y], left: [from.x, axis.x], bottom: [to.y, axis.y + axis.height],
      behind: !!(guide.compareDocumentPosition(dot) & Node.DOCUMENT_POSITION_FOLLOWING) };
  });
  for (const [a, b] of [[at.corner[0], at.dot[0]], [at.corner[1], at.dot[1]], at.left, at.bottom]) expect(a).toBeCloseTo(b, 1);
  expect(at.behind).toBe(true);
}
/** Key texts that a curve runs through. */
const covered = (page: Page) => page.locator('.sum svg').first().evaluate((svg) => {
  const texts = [...svg.querySelectorAll<SVGTextElement>('.key')].map((e) => ({ text: e.textContent!, b: e.getBBox() }));
  const bad = new Set<string>();
  for (const line of svg.querySelectorAll<SVGPathElement>('.ansys, .test'))
    for (let at = 0, long = line.getTotalLength(); at <= long; at += 1) {
      const p = line.getPointAtLength(at);
      for (const { text, b } of texts) if (p.x > b.x - 1 && p.x < b.x + b.width + 1 && p.y > b.y && p.y < b.y + b.height) bad.add(text);
    }
  return { bad: [...bad], keys: texts.length };
});
async function notched(page: Page): Promise<void> {
  await openSim(page);
  await pick(page, 'Çentikli çekme');
  await tableFromMalzeme(page);
  const card = await openRow(page, 'Test karşılaştırması');
  await page.locator('.sim input[type=file]').setInputFiles([AP50('AP50_r3.18_test1.csv'), AP50('AP50_r3.18_test2.csv')]);
  for (const [label, v] of [['Dış çap D', '12.7'], ['Çentik dibi çapı d', '6.35'], ['Çentik yarıçapı r', '3.18'], ['Ekstensometre boyu', '25.4']])
    await card.locator('.field', { hasText: label }).locator('input').fill(v);
  await expect(card.getByText(/2 test eğrisi okundu/)).toBeVisible();
  await toSizes(page);
}
async function sweepD(page: Page, from: string, to: string, n: string): Promise<void> {
  const card = await openRow(page, 'Birden çok ölçü dene');
  await card.getByRole('button', { name: /^(Delik çapı d|Çentik dibi çapı d)$/ }).click();
  const box = card.locator('.row input');
  await box.nth(0).fill(from); await box.nth(1).fill(to); await box.nth(2).fill(n);
  await toSizes(page);
}

test('an old run without 3D data shows the ANSYS picture, never an empty stage', async ({ page }) => {
  await openSim(page);
  await sizeBox(page, 'Delik çapı d').fill('8');
  await solve(page);
  await expect(scale(page)).toBeVisible();
  // a folder from before the 3D view: the same files without the scene
  const { folder } = await status(page), old = path.join(path.dirname(folder), '20260101-101010_plate');
  await mkdir(old, { recursive: true });
  for (const f of await readdir(folder)) if (!f.endsWith('_scene.json')) await writeFile(path.join(old, f), await readFile(path.join(folder, f)));
  await toSizes(page);
  await (await openHistory(page)).filter({ hasText: '1 Ocak 10:10' }).getByRole('button', { name: 'Aç' }).click();
  await expect(page.getByText(/^Eski çalışma açık: /)).toBeVisible();
  await expect(picture(page)).toBeVisible();
  await expect.poll(() => picture(page).evaluate((e: HTMLImageElement) => e.naturalWidth)).toBeGreaterThan(500);
  await expect(stage(page)).toBeHidden();
  await expect(page.getByText('Bu durumun 3D sonucu yok; ANSYS görüntüsü gösteriliyor.')).toBeVisible();
  await expect(scale(page)).toHaveCount(0); // the picture brings its own
  await kinds(page).getByRole('button', { name: 'Yer değiştirme' }).click();
  await expect(picture(page)).toHaveAttribute('src', /_deform\.png/);
  await page.getByRole('button', { name: 'Son çözüme dön' }).click();
  await expect(stage(page)).toBeVisible();
  await expect(scale(page)).toBeVisible();
});

test('a size changed after a solve: the colours leave, and the result is not offered on the new shape', async ({ page }) => {
  await openSim(page);
  await sizeBox(page, 'Delik çapı d').fill('10');
  const file = sceneFile(page);
  await solve(page);
  expect((await file).ok()).toBe(true);
  expect((await colours(page)).all).toBeGreaterThan(5000);
  await toSizes(page);
  const link = page.getByRole('button', { name: 'Sonuç ›' });
  await expect(link).toBeVisible();
  expect((await colours(page)).all).toBeLessThan(500); // plain metal
  await sizeBox(page, 'Delik çapı d').fill('20');
  await expect(link).toHaveCount(0);
  await sizeBox(page, 'Delik çapı d').fill('10');
  await expect(link).toBeVisible();
  await sizeBox(page, 'Delik çapı d').fill('20');
  // still in reach, in its own size
  await resultFromHistory(page);
  await expect(await tableRows(page)).toContainText('10');
  expect((await colours(page)).all).toBeGreaterThan(5000);
  await toSizes(page);
  await expect(sizeBox(page, 'Delik çapı d')).toHaveValue('20');
});

test('one case picker: curve, 3D and numbers change together; a case without a result shows nobody else\'s', async ({ page }) => {
  await notched(page);
  await sweepD(page, '6.35', '14.35', '3');
  await solve(page);
  const picker = page.getByRole('combobox', { name: 'Durum' });
  await expect(picker.locator('option')).toHaveText(['Durum 1 — d=6.35', 'Durum 2 — d=10.35', 'Durum 3 — d=14.35 (geçersiz)']);
  await expect(page.getByText('2/3 durum tamam')).toBeVisible();
  await expect(verdict(page)).toContainText(/Tepe kuvvet 24,\d+ kN\. Test ortalamasından/);
  const ansys = page.locator('.sum svg .ansys'), first = await ansys.getAttribute('d');
  const file = sceneFile(page);
  await kinds(page).getByRole('button', { name: 'Yer değiştirme' }).click();
  await picker.selectOption('1');
  expect((await file).url()).toContain('case_002_scene.json');
  await expect(verdict(page)).toContainText(/Tepe kuvvet 6\d(,\d+)? kN\./);
  await expect(verdict(page)).not.toContainText('Test ortalamasından');
  expect(await ansys.getAttribute('d')).not.toBe(first);
  await expect(scale(page)).toBeVisible();
  // the same case behind the rows
  const mesh = await openResultRow(page, 'Ağ');
  await expect(mesh.getByRole('combobox', { name: 'Durum' })).toHaveValue('1');
  await expect(mesh.getByText('Ağ: Fmax çözülenlerin hepsinde oturdu', { exact: false })).toBeVisible();
  await expect((await tableRows(page)).nth(1)).toHaveAttribute('aria-current', 'true');
  // kept on the way to the sizes and back
  await toSizes(page);
  await toResult(page);
  await expect(picker).toHaveValue('1');
  await expect(kinds(page).getByRole('button', { name: 'Yer değiştirme' })).toHaveAttribute('aria-pressed', 'true');
  // no result: its reason, plain metal, no scale, no curve
  await picker.selectOption('2');
  await expect(verdict(page)).toContainText('Bu durumun sonucu yok.');
  await expect(verdict(page)).toContainText('Geçersiz: çentik dibi çapı (d=14.35) dış çaptan (D=12.7) küçük olmalı.');
  await expect(ansys).toHaveCount(0);
  await expect(scale(page)).toHaveCount(0);
  await expect(picture(page)).toHaveCount(0);
  expect((await colours(page)).all).toBeLessThan(500);
  // a new run starts afresh
  await toSizes(page);
  await solve(page);
  await expect(picker).toHaveValue('0');
  await expect(kinds(page).getByRole('button', { name: 'Gerilme' })).toHaveAttribute('aria-pressed', 'true');
});

test('a flat result opened from a round one is as near as when it is opened by itself', async ({ page }) => {
  await openTensile(page);
  await toSizes(page);
  await page.getByRole('button', { name: 'Yassı', exact: true }).click();
  await solve(page);
  await expect(scale(page)).toBeVisible();
  await expect(page.locator('figure .tick', { hasText: 'Mühendislik gerilmesi, MPa' })).toBeVisible();
  // the numbers of the scale stand where two colours meet
  const places = await scale(page).evaluate((e) => {
    const mid = (r: DOMRect) => (r.left + r.right) / 2;
    const bands = [...e.querySelectorAll('.bar span')].map((b) => b.getBoundingClientRect()), marks = [...e.querySelectorAll('.marks span')].map((m) => m.getBoundingClientRect());
    return { off: [mid(marks[1]) - bands[3].left, mid(marks[2]) - bands[6].left], apart: marks.slice(1).map((m, i) => m.left - marks[i].right) };
  });
  for (const d of places.off) expect(Math.abs(d)).toBeLessThan(2);
  for (const d of places.apart) expect(d).toBeGreaterThan(6);
  const alone = (await colours(page)).all;
  await toSizes(page);
  await page.getByRole('button', { name: 'Yuvarlak', exact: true }).click();
  await solve(page);
  await expect(scale(page)).toBeVisible();
  await (await openHistory(page)).nth(1).getByRole('button', { name: 'Aç' }).click();
  await expect(page.getByText(/^Eski çalışma açık: /)).toBeVisible();
  await expect(page.getByText('Bu sonuç, şu anki ölçü ya da malzemeyle çözülmedi.')).toHaveCount(0);
  await expect(scale(page)).toBeVisible();
  expect((await colours(page)).all / alone).toBeCloseTo(1, 1);
});

test('a curve cut at the crack limit: at its end the 3D says that its step may lie past the crack', async ({ page }) => {
  await notched(page);
  const crack = await openRow(page, 'Çatlak başlangıcı');
  await crack.getByRole('button', { name: 'Elle gir' }).click();
  await crack.locator('input').first().fill('0.3');
  await toSizes(page);
  await solve(page);
  await expect(scale(page)).toBeVisible();
  const said = page.locator('.kinds').getByText(/kayıtlı çözüm adımını gösterir; bu adım başlangıçtan biraz ileride olabilir\.$/);
  await expect(said).toBeVisible();
  await page.getByRole('slider').focus();
  await page.keyboard.press('Home');
  await expect(said).toHaveCount(0);
  await page.keyboard.press('End');
  await expect(said).toBeVisible();
});

test('a slow file never lands on the next case', async ({ page }) => {
  await openSim(page);
  await sweepD(page, '5', '25', '2');
  let release!: () => void;
  const held = new Promise<void>((r) => { release = r; });
  await page.route('**/api/run/scene/case_001*', async (r) => { await held; await r.continue().catch(() => {}); });
  await solve(page);
  await expect(page.getByText('3D sonuç yükleniyor…')).toBeVisible();
  await expect(scale(page)).toHaveCount(0);
  // what stands below the curve keeps its place while a file is on its way
  const below = async () => (await page.locator('[data-row=mesh]').boundingBox())!.y, waiting = await below();
  await expect(page.getByRole('slider', { name: 'Yük' })).toHaveCount(0);
  await page.getByRole('combobox', { name: 'Durum' }).selectOption('1');
  await expect(scale(page)).toBeVisible();
  await expect(page.getByRole('slider', { name: 'Yük' })).toBeVisible();
  expect(await below()).toBeCloseTo(waiting, 0);
  const dot = await page.locator('.sum svg .dot').getAttribute('cx');
  expect(Number(dot)).toBeGreaterThan(Number(await page.locator('.sum svg .case').getAttribute('cx'))); // the wider hole
  await guided(page);
  const label = await scale(page).getAttribute('aria-label');
  release();
  await page.waitForTimeout(500);
  expect(await scale(page).getAttribute('aria-label')).toBe(label);
});

test('the scrubber moves the specimen and the reading, by mouse and by keyboard', async ({ page }) => {
  await openTensile(page);
  let files = 0;
  page.on('request', (r) => { if (r.url().includes('/scene/')) files++; });
  await solve(page);
  const slider = page.getByRole('slider', { name: 'Eğri üzerinde gez' });
  const said = page.locator('.sum .read');
  const top = Number(await slider.getAttribute('max'));
  await expect(slider).toHaveValue(String(top)); // opens at the end of the curve
  await expect(slider).toHaveAttribute('aria-valuetext', /^gerinim 0,\d+, \d+ MPa$/);
  await expect(said.locator('dt')).toHaveText(['Gerinim', 'Gerilme']);
  const values = said.locator('dd');
  const end = await colours(page), endText = await said.innerText(), endValues = await values.allInnerTexts();
  const place = () => said.locator('dt').nth(1).boundingBox();
  const second = await place();
  const box = (await slider.boundingBox())!;
  await page.mouse.click(box.x + box.width * 0.02, box.y + box.height / 2);
  expect(Number(await slider.inputValue())).toBeLessThan(top * 0.1);
  for (const i of [0, 1]) await expect(values.nth(i)).not.toHaveText(endValues[i]);
  expect(await place()).toEqual(second); // shorter or longer numbers push nothing
  // the same at every step, the longest numbers of the curve among them
  const steps = await slider.evaluate(async (el: HTMLInputElement) => {
    const before = el.value, out: { x: number; long: number }[] = [];
    for (const at of [...Array(Number(el.max) + 1).keys(), Number(before)]) {
      el.value = String(at);
      el.dispatchEvent(new Event('input', { bubbles: true }));
      await new Promise(requestAnimationFrame);
      out.push({ x: document.querySelectorAll('.sum .read dt')[1].getBoundingClientRect().x, long: document.querySelector('.sum .read dd')!.textContent!.length });
    }
    return out;
  });
  expect(new Set(steps.map((s) => s.long)).size).toBeGreaterThan(1); // there were short and long ones
  expect(new Set(steps.map((s) => s.x))).toEqual(new Set([second!.x]));
  await guided(page);
  const start = await colours(page);
  expect(differs(end, start)).toBeGreaterThan(3000);
  const dot = page.locator('.sum svg .dot'), at = await dot.getAttribute('cx');
  await page.keyboard.press('End');
  await expect(slider).toHaveValue(String(top));
  await expect(said).toHaveText(endText, { useInnerText: true });
  await guided(page);
  expect(await dot.getAttribute('cx')).not.toBe(at);
  expect(differs(end, await colours(page))).toBeLessThan(1500);
  await page.keyboard.press('ArrowLeft');
  await expect(slider).toHaveValue(String(top - 1));
  expect(files).toBe(1); // the file is not fetched again
});

test('half way along the curve the specimen is less strained and shorter than at the end', async ({ page }) => {
  await openTensile(page);
  await solve(page);
  await kinds(page).getByRole('button', { name: 'Plastik gerinim' }).click();
  await page.getByRole('button', { name: 'İçini göster' }).click(); // the highest strain is on the axis
  await expect(scale(page)).toBeVisible();
  const red = async () => { const c = await colours(page); return (c[0] ?? 0) + (c[12] ?? 0) + (c[1] ?? 0); };
  const end = await red();
  const slider = page.getByRole('slider', { name: 'Eğri üzerinde gez' });
  await slider.fill(String(Math.round(Number(await slider.getAttribute('max')) / 2)));
  expect(end).toBeGreaterThan(500);
  expect(await red()).toBeLessThan(end * 0.2);
  await expect(page.getByText(/3D kaydı/)).toHaveCount(0); // the file covers the whole curve
});

test('a 3D file that ends before the curve: said, not shown as the end', async ({ page }) => {
  await page.route('**/api/run/scene/**', async (r) => {
    const answer = await r.fetch(), file = await answer.json();
    file.frames = file.frames.slice(0, -1);
    await r.fulfill({ json: file });
  });
  await openTensile(page);
  await solve(page);
  const gap = page.getByText(/^Eğrinin bu kısmının 3D kaydı yok; son kayıtlı an gösteriliyor \(gerinim 0,\d+, \d+ MPa\)\.$/);
  await expect(gap).toBeVisible();
  await page.getByRole('slider', { name: 'Eğri üzerinde gez' }).focus();
  await page.keyboard.press('Home');
  await expect(gap).toHaveCount(0);
});

test('a file with few moments: between them the nearest one is drawn as it is, and named', async ({ page }) => {
  await page.route('**/api/run/scene/**', async (r) => {
    const file = await (await r.fetch()).json();
    file.frames = file.frames.slice(-1);
    await r.fulfill({ json: file });
  });
  await openTensile(page);
  await solve(page);
  const gap = page.getByText(/^Bu noktanın 3D kaydı yok; en yakın kayıtlı an gösteriliyor \(gerinim 0,\d+, \d+ MPa\)\.$/);
  await expect(gap).toHaveCount(0); // the end has its own
  const end = await colours(page), slider = page.getByRole('slider', { name: 'Eğri üzerinde gez' });
  await slider.fill(String(Math.round(Number(await slider.getAttribute('max')) * 0.8)));
  await expect(gap).toBeVisible();
  expect(differs(end, await colours(page))).toBeLessThan(1500);
});

test('an opened run belongs to its sizes again; one without cases has no result to go to', async ({ page }) => {
  await openTensile(page);
  await solve(page);
  await toSizes(page);
  await sizeBox(page, 'Geçiş yarıçapı R').fill('12');
  await solve(page);
  await (await openHistory(page)).nth(1).getByRole('button', { name: 'Aç' }).click();
  await expect(page.getByText(/^Eski çalışma açık: /)).toBeVisible();
  await toSizes(page);
  await expect(page.getByRole('button', { name: 'Sonuç ›' })).toBeVisible();
  const rows = await openHistory(page);
  await expect(page.getByRole('button', { name: 'Sonucu göster' })).toBeVisible();
  await page.route('**/api/runs/open', async (r) => { const a = await r.fetch(); await r.fulfill({ json: { ...(await a.json()), rows: [] } }); });
  await rows.first().getByRole('button', { name: 'Aç' }).click();
  await expect(page.getByText('Bu çalışmada kayıtlı sonuç yok.')).toBeVisible();
  await openHistory(page);
  await expect(rows.first()).toContainText('şu an açık');
  await expect(page.getByRole('button', { name: 'Sonucu göster' })).toHaveCount(0);
});

test('an averaged material: three specimens are three tests, the mean has its own name', async ({ page }) => {
  await changed(page, (job) => {
    job.specimen_curves = [1, 0.98, 1.02].map((k, i) => ({ name: `${i}.csv`, points: job.test_curve.map(([x, y]: number[]) => [x, y * k]) }));
  });
  await openTensile(page);
  await solve(page);
  await expect(page.locator('.sum svg .key')).toHaveText(['kalın çizgi: ANSYS', 'gri kesikli: 3 gerçek test', 'renkli kesikli: testlerin ortalaması']);
  await expect(page.locator('.sum svg .test')).toHaveCount(4);
});

test('rows that go on behind the buttons are hinted at, and the hint goes at the end', async ({ page }) => {
  await notched(page);
  await sweepD(page, '5.35', '7.35', '2');
  await solve(page);
  await toSizes(page);
  await solve(page);
  await (await openHistory(page)).nth(1).getByRole('button', { name: 'Karşılaştır' }).click();
  await closeHistory(page);
  await page.setViewportSize({ width: 1360, height: 765 });
  const acts = page.locator('.sum .acts');
  await expect(acts).toHaveClass(/more/);
  await page.locator('.sim .panel').evaluate((e) => { e.scrollTop = e.scrollHeight; });
  await expect(acts).not.toHaveClass(/more/);
  const last = (await page.locator('[data-row=table]').boundingBox())!;
  expect(last.y + last.height).toBeLessThanOrEqual((await acts.boundingBox())!.y + 1);
});

test('the inverse page shows a run on its way, its Durdur and its failure', async ({ page }) => {
  await openTensile(page);
  await solve(page);
  await page.locator('.row-link', { hasText: 'Ters çözüm' }).click();
  let state = 'çözülüyor';
  await page.route('**/api/run', async (r) => {
    if (r.request().method() !== 'GET') return r.continue();
    const a = await r.fetch(), job = await a.json();
    await r.fulfill({ json: { ...job, state, error: state === 'hata' ? 'Deneme hatası.' : null } });
  });
  await page.reload();
  await page.locator('.row-link', { hasText: 'Ters çözüm' }).click();
  const at = page.locator('.sim .page');
  await expect(at.getByRole('button', { name: 'Durdur' })).toBeVisible();
  await expect(at.getByRole('progressbar', { name: 'Çözüm' })).toBeVisible();
  state = 'hata';
  await expect(at.getByRole('alert')).toHaveText('Deneme hatası.');
});

test('all four specimens: the key stands clear of the curves and the reading fits, at every window size', async ({ page }) => {
  test.setTimeout(90_000 * slow);
  const heights = new Map([[765, 174], [950, 248], [1080, 280]]);
  const check = async (name: string) => {
    for (const width of [900, 1000, 1360, 1700]) for (const [height, H] of heights) {
      await page.setViewportSize({ width, height });
      const where = `${name} ${width}x${height}`;
      await expect(page.locator('.sum svg').first(), where).toHaveAttribute('height', String(H));
      await expect.poll(() => covered(page), where).toEqual({ bad: [], keys: 2 });
      const fit = await page.locator('.sum .under').evaluate((e) => {
        const r = (x: Element) => x.getBoundingClientRect(), all = [...e.querySelectorAll('.read > div, .link')].map(r);
        const base = (x: Element) => { const s = document.createElement('span'); s.style.cssText = 'display:inline-block;width:0;height:0'; x.append(s); const y = r(s).bottom; s.remove(); return y; };
        return { apart: all.every((a, i) => !i || all[i - 1].right <= a.left), inside: all.at(-1)!.right <= r(e).right + 1,
          level: Math.abs(base(e.querySelector('dd')!) - base(e.querySelector('.link')!)) < 1.5, wide: document.documentElement.scrollWidth };
      });
      expect(fit, where).toEqual({ apart: true, inside: true, level: true, wide: width });
    }
  };
  await openTensile(page);
  await solve(page);
  await check('round');
  await toSizes(page);
  await page.getByRole('group', { name: 'Model şekli' }).getByRole('button', { name: 'Yassı' }).click();
  await solve(page);
  await check('flat');
  await notched(page);
  await solve(page);
  await expect(page.locator('.sum .read dt')).toHaveText(['Uzama', 'Kuvvet']);
  await check('notched');
  await pick(page, 'Delikli plaka');
  await solve(page);
  await expect(page.locator('.sum .read')).toBeVisible();
  await check('plate');
});

test('an old run open at 765 px: the hint says that the panel goes on', async ({ page }) => {
  await openTensile(page);
  await solve(page);
  await toSizes(page);
  await solve(page);
  await (await openHistory(page)).nth(1).getByRole('button', { name: 'Aç' }).click();
  await page.setViewportSize({ width: 1360, height: 765 });
  await expect(page.getByText(/^Eski çalışma açık: /)).toBeVisible();
  const acts = page.locator('.sum .acts');
  await expect(acts).toHaveClass(/more/);
  await page.locator('.sim .panel').evaluate((e) => { e.scrollTop = e.scrollHeight; });
  await expect(acts).not.toHaveClass(/more/);
});

test('the kind changes the colours and the scale; İçini göster cuts a round body', async ({ page }) => {
  await openTensile(page);
  await solve(page);
  await expect(scale(page)).toHaveAttribute('aria-label', /MPa/);
  const stress = await colours(page);
  await kinds(page).getByRole('button', { name: 'Yer değiştirme' }).click();
  await expect(scale(page)).toHaveAttribute('aria-label', / mm/);
  await expect(scale(page)).toContainText(/^0.*\d mm\s*$/);
  expect(differs(stress, await colours(page))).toBeGreaterThan(3000);
  await kinds(page).getByRole('button', { name: 'Plastik gerinim' }).click();
  await expect(scale(page)).not.toHaveAttribute('aria-label', /mm|MPa/);
  const cut = page.getByRole('button', { name: 'İçini göster' });
  await cut.click();
  await expect(cut).toHaveAttribute('aria-pressed', 'true');
  await toSizes(page);
  await page.getByRole('group', { name: 'Model şekli' }).getByRole('button', { name: 'Yassı' }).click();
  await solve(page);
  await expect(scale(page)).toBeVisible();
  await expect(cut).toHaveCount(0);
});

test('plate: the exaggeration is said and Yük moves the drawing', async ({ page }) => {
  await openSim(page);
  await solve(page);
  await expect(page.getByText('uzama büyütülerek gösterilir')).toBeVisible();
  await expect(verdict(page)).toContainText(/ortalamanın 2,\d+ katı\. Heywood hesabından %/);
  const load = page.getByRole('slider', { name: 'Yük' });
  await expect(load).toHaveAttribute('aria-valuetext', '%100');
  const full = await colours(page);
  await load.focus();
  await page.keyboard.press('Home');
  await expect(load).toHaveAttribute('aria-valuetext', '%0');
  await expect(page.locator('.sum .read')).toHaveText('Yük %0', { useInnerText: true });
  await guided(page); // to the shown case
  expect(differs(full, await colours(page))).toBeGreaterThan(3000);
});

test('refine from the Ağ page: Durdur, then the 3D of the finer mesh', async ({ page }) => {
  await openTensile(page);
  await solve(page);
  await expect(page.locator('.row-link', { hasText: 'Ağ' })).toContainText('yerel değerler oturmadı');
  await expect(verdict(page)).toContainText('bu değerlere henüz güvenme');
  const mesh = await openResultRow(page, 'Ağ');
  await expect(mesh.locator('tbody tr')).toHaveCount(3);
  let release!: () => void;
  const held = new Promise<void>((r) => { release = r; });
  await page.route('**/api/run', async (r) => { if (r.request().method() === 'GET') await held; await r.continue(); });
  const file = page.waitForRequest((r) => r.url().includes('/scene/') && r.url().endsWith('&v=3'));
  await mesh.getByRole('button', { name: 'Ağı bir adım daha sıklaştır' }).click();
  await expect(mesh.getByRole('button', { name: 'Durdur' })).toBeVisible();
  await expect(mesh.getByRole('progressbar')).toBeVisible();
  release();
  await file;
  await expect(mesh.locator('tbody tr')).toHaveCount(4);
  await mesh.getByRole('button', { name: 'Sonuca dön' }).click();
  await expect(page.locator('[data-row=mesh]')).toBeFocused();
  await expect(scale(page)).toBeVisible();
});

test('a report on its way survives going to the sizes', async ({ page }) => {
  await openSim(page);
  await solve(page);
  let release!: () => void;
  const held = new Promise<void>((r) => { release = r; });
  await page.evaluate(() => { (window as any).showSaveFilePicker = undefined; });
  await page.route('**/api/run/report?*', async (r) => { await held; await r.fulfill({ body: '%PDF-1', contentType: 'application/pdf' }); });
  await page.getByRole('button', { name: 'Raporu kaydet' }).click();
  await expect(page.getByRole('button', { name: 'Rapor hazırlanıyor…' })).toBeDisabled();
  await toSizes(page);
  await toResult(page);
  await expect(page.getByRole('button', { name: 'Rapor hazırlanıyor…' })).toBeDisabled();
  release();
  await expect(page.getByText(/✔ Rapor/)).toBeVisible();
});

test('a broken 3D file falls back to the picture', async ({ page }) => {
  await page.route('**/api/run/scene/**', (r) => r.fulfill({ json: { v: 1, frames: [] } }));
  const warned: string[] = [];
  page.on('console', (c) => { if (c.type() === 'warning') warned.push(c.text()); });
  await openTensile(page);
  await solve(page);
  await expect(page.getByText('3D sonuç açılamadı; ANSYS görüntüsü gösteriliyor.')).toBeVisible();
  await expect(picture(page)).toBeVisible();
  await expect(stage(page)).toBeHidden();
  await expect(verdict(page)).toContainText('Tepe kuvvet'); // nothing else is lost
  expect(warned.join()).toContain('case_001_scene.json'); // the reason can be found
  const big = page.getByRole('button', { name: 'Görüntüyü büyüt' });
  await big.click();
  await expect(page.getByRole('dialog', { name: /von Mises/ })).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(big).toBeFocused();
  await expect(page.locator('.sum')).toBeVisible();
});

test('no WebGL: the picture, and everything else still works', async ({ page }) => {
  await page.addInitScript(() => {
    const real = HTMLCanvasElement.prototype.getContext as (...a: unknown[]) => unknown;
    HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, type: string, ...rest: unknown[]) {
      return type.includes('webgl') ? null : real.call(this, type, ...rest);
    } as typeof HTMLCanvasElement.prototype.getContext;
  });
  await openTensile(page);
  await solve(page);
  await expect(page.getByText('3D görüntü bu ekranda çizilemiyor; ANSYS görüntüsü gösteriliyor.')).toBeVisible();
  await expect(picture(page)).toBeVisible();
  await kinds(page).getByRole('button', { name: 'Plastik gerinim' }).click();
  await expect(picture(page)).toHaveAttribute('src', /_plastic\.png/);
  await expect(page.getByRole('slider', { name: 'Eğri üzerinde gez' })).toBeVisible();
});

test('a partial curve and a failed case say so at the top', async ({ page }) => {
  let kind: 'partial' | 'loading' | 'failed' = 'partial';
  await changed(page, (job) => {
    Object.assign(job.rows[0], { pictures: {}, ...(kind === 'loading' ? {} : { scene: null }), mesh: [], mesh_level: null, flags: [],
      ...(kind !== 'failed' ? { status: 'yakınsamadı', message: 'Çözüm yakınsamadı; eğrinin çözülebilen kısmı kaydedildi.' } : { status: 'hata', message: 'Çözüm hatası.', outputs: {} }) });
  });
  await openTensile(page);
  await solve(page);
  await expect(verdict(page)).toContainText('Çözülen kısımda en yüksek kuvvet');
  await expect(verdict(page)).toContainText('Bu eğri yarım kaldı; karşılaştırma yalnızca çözülen kısım içindir.');
  await expect(verdict(page)).not.toContainText('Tepe kuvvet ');
  await expect(stage(page)).toBeVisible();
  await expect(page.getByText('Bu durumun 3D sonucu ve ANSYS görüntüsü yok; numune renksiz gösteriliyor.')).toBeVisible();
  await expect(page.getByText('ANSYS görüntüsü gösteriliyor.')).toHaveCount(0);
  // a 3D file on its way is said without a picture too
  let release!: () => void;
  const held = new Promise<void>((r) => { release = r; });
  await page.route('**/api/run/scene/**', async (r) => { await held; await r.fulfill({ status: 404, json: {} }); });
  kind = 'loading';
  await page.reload();
  await expect(page.getByText('3D sonuç yükleniyor…')).toBeVisible();
  release();
  await expect(page.getByText('3D sonuç açılamadı; bu durumun ANSYS görüntüsü de yok.')).toBeVisible();
  kind = 'failed';
  await page.reload();
  await expect(verdict(page)).toContainText('Bu durumun sonucu yok.');
  await expect(verdict(page)).toContainText('Çözüm hatası.');
  await expect(page.locator('.sum svg .ansys')).toHaveCount(0);
  await expect(await tableRows(page)).toContainText('hata');
});

test('the names of the lines are not cut at the edge of the chart, in either language', async ({ page }) => {
  await openSim(page);
  await solve(page);
  for (const lang of ['en', 'tr']) {
    await page.request.put('/api/settings', { data: { lang } });
    await page.reload();
    const keys = page.locator('.sum svg .key');
    await expect(keys).toHaveCount(2);
    const over = await keys.evaluateAll((all) => all.map((e) => {
      const k = e.getBoundingClientRect(), s = e.closest('svg')!.getBoundingClientRect();
      return Math.max(k.right - s.right, s.left - k.left);
    }));
    expect(Math.max(...over)).toBeLessThanOrEqual(0);
  }
});

test('a pull curve of one point: nothing to slide, but the point is marked and read', async ({ page }) => {
  await openTensile(page);
  await solve(page);
  await changed(page, (job) => { job.rows[0].outputs.curve = [[0.1, 5000]]; job.rows[0].outputs.eng_curve = [[0.002, 41]]; });
  await page.reload();
  await expect(page.locator('.sum .read')).toBeVisible();
  await expect(page.locator('.sum .read dd')).toHaveText(['0,002', '41MPa']);
  await expect(page.getByRole('slider', { name: 'Eğri üzerinde gez' })).toHaveCount(0);
  await expect(page.locator('.sum svg .dot')).toBeVisible();
});

test('the full chart is a dialog: focus stays inside, Escape closes only it and the focus comes back', async ({ page }) => {
  await openTensile(page);
  await solve(page);
  const open = page.getByRole('button', { name: 'Grafiği büyüt' });
  const dialog = await bigChart(page);
  const inside = () => page.evaluate(() => !!document.activeElement?.closest('dialog') || document.activeElement === document.body);
  for (let i = 0; i < 6; i++) { await page.keyboard.press('Tab'); expect(await inside()).toBe(true); }
  await page.keyboard.press('Escape');
  await expect(dialog).toHaveCount(0);
  await expect(open).toBeFocused();
  await expect(page.locator('.sum')).toBeVisible();
  await openResultRow(page, 'Sonuç tablosu');
  await page.keyboard.press('Escape'); // page → result
  await expect(page.locator('[data-row=table]')).toBeFocused();
  await page.keyboard.press('Escape'); // result → sizes
  await expect(page.locator('.sizes')).toBeVisible();
});

test('nothing overlaps or runs out of the window: both themes and languages, 1700 to 900 px', async ({ page }) => {
  await notched(page);
  await sweepD(page, '5.35', '7.35', '2');
  await solve(page);
  await expect(scale(page)).toBeVisible();
  const check = async (where: string) => {
    const at = await page.evaluate(() => {
      const r = (e: Element) => e.getBoundingClientRect();
      const panel = document.querySelector('.sim .panel')!, p = r(panel);
      const out = [...panel.querySelectorAll('button, a, select, input, p, h2, svg, .scale')].filter((e) => !e.closest('.scroll, .plot') && r(e).width && (r(e).left < p.left - 1 || r(e).right > p.right + 1)).map((e) => e.textContent!.slice(0, 40));
      const kinds = document.querySelector('.sim .kinds'), k = kinds && r(kinds);
      // the buttons do not cover each other; those that stay in sight while the menu scrolls are looked at in their own place, at its end
      panel.scrollTop = panel.scrollHeight;
      const b = [...panel.querySelectorAll('.two button, .links > *, .under > *')].map(r);
      const hit = b.some((x, i) => b.some((y, j) => i < j && x.left < y.right - 1 && y.left < x.right - 1 && x.top < y.bottom - 1 && y.top < x.bottom - 1));
      return { out, hit, wide: document.documentElement.scrollWidth, kinds: !k || k.right <= p.left + 1 || k.bottom <= p.top + 1 ? true : [k.left, k.right, k.top, k.bottom, p.left, p.top].map(Math.round), low: panel.scrollWidth <= panel.clientWidth + 1 };
    });
    expect(at, where).toEqual({ out: [], hit: false, wide: page.viewportSize()!.width, kinds: true, low: true });
  };
  const themeButton = page.getByRole('button', { name: /temaya geç|Switch to/ });
  try {
    for (const lang of ['TR', 'EN']) {
      await page.getByRole('button', { name: lang, exact: true }).click();
      for (const [width, height] of [[1700, 950], [1360, 765], [1000, 765], [900, 765]]) {
        await page.setViewportSize({ width, height });
        await check(`${lang} ${width}`);
        for (const key of ['mesh', 'crack', 'table']) {
          await page.locator(`[data-row=${key}]`).click();
          await check(`${lang} ${width} ${key}`);
          await page.locator('.page > .word').click();
        }
      }
    }
    // the text of the result reads on both grounds
    for (let i = 0; i < 2; i++) {
      await themeButton.click();
      await page.waitForTimeout(300);
      const low = await page.evaluate(() => {
        const rgb = (c: string) => { const x = document.createElement('canvas').getContext('2d')!; x.fillStyle = c; x.fillRect(0, 0, 1, 1); return [...x.getImageData(0, 0, 1, 1).data].slice(0, 3); };
        const lum = (c: string) => { const [r, g, b] = rgb(c).map((v) => { const s = v / 255; return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
        const bg = lum(getComputedStyle(document.body).backgroundColor);
        const ratio = (c: string) => { const l = lum(c); return (Math.max(l, bg) + 0.05) / (Math.min(l, bg) + 0.05); };
        const bad: string[] = [];
        for (const e of document.querySelectorAll('.sum p, .sum .state, .sum .name, .sum dt, .sum dd, .sum .link, .sum h2, .kinds button, .kinds p, .ends span')) if (ratio(getComputedStyle(e).color) < 4.5) bad.push(e.textContent!.slice(0, 40));
        for (const e of document.querySelectorAll('.sum svg text')) if (ratio(getComputedStyle(e).fill) < 4.5) bad.push(e.textContent!);
        for (const e of document.querySelectorAll('.sum svg .ansys, .sum svg .test, .sum svg .axis')) if (ratio(getComputedStyle(e).stroke) < 3) bad.push(e.getAttribute('class')!);
        return bad;
      });
      expect(low).toEqual([]);
    }
  } finally {
    await page.request.put('/api/settings', { data: { lang: 'tr' } });
  }
});
