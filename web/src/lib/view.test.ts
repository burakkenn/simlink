import { describe, it, expect } from 'vitest';
import { jobText, heywood, runCardError } from './view';

const j = (state: any, extra = {}) => ({ state, i: 1, n: 4, rows: [], folder: null, error: null, template: 'plate', stopping: false, ...extra });

describe('jobText', () => {
  it('never claims ANSYS is ready', () => {
    expect(jobText(null)).toBe('Boşta · çözümde İTÜ VPN gerekir');
    expect(jobText(j('çözülüyor'))).toBe('Çözülüyor · 1/4');
    expect(jobText(j('çözülüyor', { stopping: true }))).toBe('Durduruluyor… (bu durum bitince)');
  });
  it('finished run of the other template reads as idle; a running one still shows', () => {
    expect(jobText(j('bitti'), 'tensile')).toBe('Boşta · çözümde İTÜ VPN gerekir');
    expect(jobText(j('bitti'), 'plate')).toBe('Bitti');
    expect(jobText(j('çözülüyor'), 'tensile')).toBe('Çözülüyor · 1/4');
  });
  it('stopping while ANSYS starts says so, not "this case"', () => {
    expect(jobText(j('ANSYS açılıyor', { stopping: true }))).toBe('Durduruluyor… (ANSYS açılınca)');
  });
  it('heywood', () => expect(heywood(0.2)).toBeCloseTo(2.512, 3));
});

describe('runCardError', () => {
  it('shows run errors only; general ones have their own line', () => {
    expect(runCardError({ message: 'Zaten bir çözüm sürüyor.', field: 'run' })).toBe('Zaten bir çözüm sürüyor.');
    expect(runCardError({ message: 'Beklenmeyen hata', field: 'genel' })).toBeNull();
    expect(runCardError(null)).toBeNull();
  });
});

import { pictureUrl, caseLabel, PICTURE_LABELS } from './view';

const row = (params: Record<string, number>, pictures?: Record<string, string>) =>
  ({ params, status: 'tamam', outputs: {}, reference: null, ref_error_pct: null, mesh_change_pct: null, flags: [], message: '', pictures }) as any;

describe('pictures', () => {
  it('url names the run so a new run never shows an old image', () => {
    expect(pictureUrl('C:/runs/a b', 'case_001_vonmises.png')).toBe('/api/run/picture/case_001_vonmises.png?run=C%3A%2Fruns%2Fa%20b');
    // a refine rewrites the same file name: the mesh level makes the browser fetch it again
    expect(pictureUrl('C:/r', 'case_001_vonmises.png', 3)).toBe('/api/run/picture/case_001_vonmises.png?run=C%3A%2Fr&v=3');
  });
  it('case label lists only the parameters that change', () => {
    const rows = [row({ d: 5, W: 50 }), row({ d: 15, W: 50 })];
    expect(caseLabel(rows, 1)).toBe('Durum 2 — d=15');
    expect(caseLabel([row({ d: 5 })], 0)).toBe('Durum 1');
  });
  it('labels every kind', () => {
    expect(Object.keys(PICTURE_LABELS).sort()).toEqual(['deform', 'plastic', 'vonmises']);
  });
});

import { paramBadge } from './view';

describe('paramBadge', () => {
  it('says where a box value came from', () => {
    expect(paramBadge('test', undefined)).toEqual({ text: 'testten', warn: false });
    expect(paramBadge('elle', 'varsayılan — testte yok')).toEqual({ text: 'elle', warn: false });
    expect(paramBadge(undefined, 'varsayılan — test yassı')).toEqual({ text: 'varsayılan — test yassı', warn: true });
    expect(paramBadge(undefined, undefined)).toBeNull();
  });
});

describe('TEMPLATE_NAMES', () => {
  it('names the three tabs', async () => {
    const { TEMPLATE_NAMES } = await import('./view');
    expect(TEMPLATE_NAMES).toEqual({ plate: 'Delikli plaka', tensile: 'Çekme numunesi', notched: 'Çentikli çekme', flat: 'Yassı çekme' });
  });
});

describe('mesh texts', () => {
  const row = (level: number | null, flags: string[] = [], change: number | null = level ? 0.5 : null) => ({
    params: {}, status: 'tamam', outputs: {}, reference: null, ref_error_pct: null, mesh_change_pct: change, flags, message: '',
    mesh: level === null ? [] : Array.from({ length: level + 1 }, (_, i) => ({ level: i, n_elem: 100 * 4 ** i, value: 1 })),
    mesh_level: level,
  }) as any;
  it('meshStep', async () => {
    const { meshStep } = await import('./view');
    expect(meshStep(row(2))).toBe('3 ✓');
    expect(meshStep(row(3, ['ağ yetersiz']))).toBe('4 !');
    expect(meshStep(row(1, ['ağ yakınsamadı']))).toBe('2 !');
    expect(meshStep(row(null))).toBe('');
    expect(meshStep(row(1, [], null))).toBe('2 –'); // zero output: change never measured
    expect(meshStep({ ...row(null), mesh: undefined, mesh_level: undefined })).toBe(''); // older runs
  });
  it('meshSummary', async () => {
    const { meshSummary } = await import('./view');
    expect(meshSummary([row(2)], 'F_max')).toBe('Ağ: F_max 3. adımda oturdu');
    expect(meshSummary([row(2, ['yerel değer oturmadı'])], 'F_max')).toBe('Ağ: F_max 3. adımda oturdu, yerel değerler henüz oturmadı');
    expect(meshSummary([row(1, ['ağ yakınsamadı']), row(3, ['ağ yetersiz'])], 'F_max')).toBe('Ağ: 1 durumda yetersiz · Ağ: 1 durumda sık ağ çözülemedi');
    expect(meshSummary([row(3, ['ağ yetersiz'])], 'F_max')).toBe('Ağ: F_max 4. adımda da oturmadı');
    expect(meshSummary([row(1, ['ağ yakınsamadı'])], 'F_max')).toBe('Ağ: 3. adım çözülemedi, 2. ağ kullanıldı');
    expect(meshSummary([row(1), row(2)], 'F_max')).toBe('Ağ: F_max bütün durumlarda oturdu (en çok 3. adım)');
    expect(meshSummary([row(1), row(3, ['ağ yetersiz']), row(3, ['ağ yetersiz'])], 'F_max')).toBe('Ağ: 2 durumda yetersiz');
    expect(meshSummary([row(null)], 'F_max')).toBe('');
    expect(meshSummary([row(1, [], null)], 'F_max')).toBe('Ağ: 2 ağ çözüldü, sonuç sıfır olduğu için fark ölçülemedi');
    expect(meshSummary([row(1, ['ağ yakınsamadı', 'ağ yetersiz'], 4.08)], 'F_max'))
      .toBe('Ağ: 3. adım çözülemedi, 2. ağ kullanıldı — son fark %4.1, sınırın (%2) üstünde');
    expect(meshSummary([row(1), row(2, [], null)], 'F_max')).toBe('Ağ: 1 durumda fark ölçülemedi');
    const failed = { ...row(null), status: 'yakınsamadı' };
    expect(meshSummary([row(1), row(2), failed], 'F_max')).toBe('Ağ: F_max çözülenlerin hepsinde oturdu (en çok 3. adım)');
    expect(meshSummary([row(2), failed], 'F_max')).toBe('Ağ: F_max çözülenlerin hepsinde oturdu (en çok 3. adım)');
    expect(meshSummary([row(2), { ...row(null), status: 'geçersiz' }], 'F_max')).toBe('Ağ: F_max çözülenlerin hepsinde oturdu (en çok 3. adım)');
  });
});

describe('unmeasured', () => {
  it('a value missing or zero on the last two meshes is not "converged"', async () => {
    const { unmeasured } = await import('./view');
    const r = (a: number | null, b: number | null) => ({ mesh: [{ level: 0, n_elem: 1, value: 1, local: { epeq_max: a } },
      { level: 1, n_elem: 4, value: 1, local: { epeq_max: b } }] }) as any;
    expect(unmeasured(r(0.1, 0.1), ['epeq_max'])).toEqual([]);
    expect(unmeasured(r(0.1, null), ['epeq_max'])).toEqual(['epeq_max']);
    expect(unmeasured(r(0, 0), ['epeq_max'])).toEqual(['epeq_max']);
  });
});

describe('meshRange', () => {
  it('never zooms in closer than ±3 % of the chosen value', async () => {
    const { meshRange } = await import('./view');
    expect(meshRange([24.15, 24.13], 24.13)).toEqual([24.13 * 0.97, 24.13 * 1.03]);
    const [lo, hi] = meshRange([30, 24], 24);
    expect(lo).toBeLessThan(24 * 0.97); expect(hi).toBeGreaterThan(30); // a big change gets a little padding
  });
  it('never collapses for a zero or negative value', async () => {
    const { meshRange } = await import('./view');
    const [a, b] = meshRange([0, 0], 0);
    expect(b).toBeGreaterThan(a);
    const [c, d] = meshRange([-10], -10);
    expect(c).toBeLessThan(-10); expect(d).toBeGreaterThan(-10);
  });
});

describe('ters çözüm texts', () => {
  const cs = (over: Record<string, unknown> = {}) => ({
    state: 'bitti', i: 9, max: 40, error: null, trials: [], best: { w: 0.62, pct: 1.13, settled: true, edge: false },
    old_pct: 6.84, old_fd: [], new_fd: [], test_fd: [], old_table: [], new_table: [], folder: null, stale: false, stopping: false,
    ...over,
  }) as any;
  it('fitSummary', async () => {
    const { fitSummary } = await import('./view');
    expect(fitSummary(cs())).toBe('✔ 9 denemede uyum sağlandı: tepeden sonra testle ortalama fark %1.1 (eski tahminle %6.8).');
    expect(fitSummary(cs({ old_pct: null }))).toBe('✔ 9 denemede uyum sağlandı: tepeden sonra testle ortalama fark %1.1.');
    expect(fitSummary(cs({ best: { w: 0.4, pct: 3.46, settled: false, edge: false } })))
      .toBe('! Yeterli uyum sağlanamadı — en iyi ortalama fark %3.5 (sınır %2).');
    expect(fitSummary(cs({ best: { w: 1, pct: 3.46, settled: false, edge: true } })))
      .toBe('! Yeterli uyum sağlanamadı — en iyi ortalama fark %3.5 (sınır %2). Ayar ucuna dayandı: formül bu teste yetmeyebilir.');
    expect(fitSummary(cs({ state: 'durduruldu', i: 3 }))).toBe('Durduruldu: 3 denemede en iyi ortalama fark %1.1.');
    expect(fitSummary(cs({ best: null }))).toBe('');
    expect(fitSummary(cs({ old_pct: 2.21, best: { w: 0.01, pct: 5.43, settled: false, edge: true, worse: true } })))
      .toBe('! Bulunan eğri eski tahminden iyi değil (fark %5.4, eskisi %2.2); eski tahmin kalıyor.');
    expect(fitSummary(cs({ old_pct: 2.2085, best: { w: 0.4, pct: 2.2133, settled: false, edge: false, worse: true } })))
      .toBe('Bulunan eğri eski tahminden daha iyi değil (ikisinin de testle farkı yaklaşık %2.2); eski tahmin kalıyor.');
    expect(fitSummary(cs({ best: { w: 0.4, pct: 2.04, settled: false, edge: false } }))).toContain('%2.04 (sınır %2)');
  });
  it('splitKnown finds where the new tail starts', async () => {
    const { splitKnown } = await import('./view');
    expect(splitKnown([[0, 300], [0.1, 400], [0.5, 500]], [[0, 300], [0.1, 400], [0.18, 450], [0.3, 470]])).toBe(2);
    expect(splitKnown([], [[0, 1]])).toBe(0);
  });
});

describe('hasPostPeak', () => {
  it('needs at least 3 test points after the force peak, before fracture', async () => {
    const { hasPostPeak } = await import('./view');
    const rise: [number, number][] = [[0, 0], [0.1, 300], [0.2, 400]];
    expect(hasPostPeak(null)).toBe(false);
    expect(hasPostPeak(rise)).toBe(false); // ends at the peak
    expect(hasPostPeak([...rise, [0.21, 399], [0.22, 398]])).toBe(false); // 2 points after
    expect(hasPostPeak([...rise, [0.21, 399], [0.22, 398], [0.23, 396]])).toBe(true);
    expect(hasPostPeak([...rise, [0.21, 399], [0.22, 100], [0.23, 90], [0.24, 80]])).toBe(false); // fracture right after
  });
});

describe('isTensile and flat texts', () => {
  it('tensile and flat pull a smooth specimen', async () => {
    const { isTensile, inverseTimeText } = await import('./view');
    expect(['plate', 'tensile', 'notched', 'flat'].map(isTensile)).toEqual([false, true, false, true]);
    expect(isTensile(null)).toBe(false);
    expect(inverseTimeText('tensile')).toBe('Yaklaşık 10–20 dakika sürer.');
    expect(inverseTimeText('flat')).toBe('Yassı numunede her deneme yaklaşık 5–10 dakika sürdüğü için yaklaşık 1–2 saat sürer.');
  });
  it('the inverse note: flat was tried on a real test, round not yet', async () => {
    const { inverseNote } = await import('./view');
    expect(inverseNote('flat')).toBe('Not: Gerçek Al6061 testiyle iki yassı numunede denendi. Boyun sonrası kısımda testle ortalama fark birinde %0,9, ötekinde %3,9 çıktı; ikincisi %2 sınırımızı geçemedi. Grafiklere bakıp sonucu kendin kontrol et.');
    expect(inverseNote('tensile')).toBe('Not: Bu özellik henüz gerçek bir çekme testiyle doğrulanmadı. Kullanmadan önce grafiklere bakıp sonucu kendin kontrol et.');
  });
});

describe('mesh refine texts', () => {
  const row = (extra = {}) => ({
    params: {}, status: 'tamam', outputs: {}, reference: null, ref_error_pct: null, mesh_change_pct: null,
    flags: ['yerel değer oturmadı'], message: '', mesh_level: 1, can_refine: true,
    mesh: [{ level: 0, n_elem: 412, value: 31850, local: { seqv_max: 612, epeq_max: 0.071 } },
           { level: 1, n_elem: 1160, value: 31920, local: { seqv_max: 631, epeq_max: 0.083 } }],
    unsettled: ['seqv_max', 'epeq_max'], ...extra }) as any;

  it('timeRange rounds a solve time into a friendly range', async () => {
    const { timeRange } = await import('./view');
    expect(timeRange(30)).toBe("1 dk'dan az");
    expect(timeRange(90)).toBe('2–4 dk');
    expect(timeRange(4000)).toBe('2–4 sa');
    expect(timeRange(null)).toBe('');
  });

  it('jobText says the mesh is being refined', async () => {
    const { jobText } = await import('./view');
    expect(jobText({ state: 'çözülüyor', i: 1, n: 2, rows: [], folder: null, error: null, template: 'tensile',
      stopping: false, mode: 'refine' } as any)).toBe('Ağ sıklaştırılıyor · 1/2');
  });

  it('refineNote names the values still moving, like the preview', async () => {
    const { refineNote } = await import('./view');
    expect(refineNote(row())).toBe(
      '⚠ Kuvvet 2. ağda oturdu, ama modeldeki en yüksek von Mises gerilmesi (%3.1) ve en büyük eşdeğer plastik gerinim (%16.9) hâlâ değişiyor (sınır %2). Bu sayılara henüz güvenme.');
    expect(refineNote(row({ unsettled: ['F_max', 'epeq_max'] }))).toBe(
      '⚠ 2. ağda kuvvet (%0.2) ve modeldeki en büyük eşdeğer plastik gerinim (%16.9) hâlâ değişiyor (sınır %2). Bu sayılara henüz güvenme.');
    expect(refineNote(row({ unsettled: ['epeq_max'] }))).toBe(
      '⚠ Kuvvet 2. ağda oturdu, ama modeldeki en büyük eşdeğer plastik gerinim (%16.9) hâlâ değişiyor (sınır %2). Bu sayıya henüz güvenme.');
    expect(refineNote(row({ unsettled: [] }))).toBe('');
  });
});

describe('hasSavedResults', () => {
  const j = (state: string, folder: string | null = 'C:/r') => ({ state, folder } as any);
  const row = { status: 'tamam' } as any;
  it('a finished, stopped or failed run with saved cases offers the folder and the report', async () => {
    const { hasSavedResults } = await import('./view');
    expect(hasSavedResults(j('bitti'), [row])).toBe(true);
    expect(hasSavedResults(j('durduruldu'), [row])).toBe(true);
    expect(hasSavedResults(j('hata'), [row])).toBe(true);
    expect(hasSavedResults(j('hata'), [])).toBe(false); // ANSYS never opened: nothing to report
    expect(hasSavedResults(j('hata', null), [row])).toBe(false);
    expect(hasSavedResults(j('çözülüyor'), [row])).toBe(false);
    expect(hasSavedResults(null, [row])).toBe(false);
  });
});

describe('tensile sweep', () => {
  const r = (params: Record<string, number>, outputs: Record<string, unknown> = {}) =>
    ({ params, status: 'tamam', outputs, flags: [], reference: null, ref_error_pct: null, mesh_change_pct: null, message: '' }) as any;

  it('sweepTime: a rough total from the per-case time of the template', async () => {
    const { sweepTime } = await import('./view');
    expect(sweepTime('notched', 4)).toBe('tahmini süre 4–8 dk');
    expect(sweepTime('tensile', 1)).toBe('tahmini süre 1–2 dk');
    expect(sweepTime('flat', 6)).toBe('tahmini süre 1–2 sa');
    expect(sweepTime('plate', 9)).toBe('');
  });

  it('sweptKeys: the parameters that change between the cases', async () => {
    const { sweptKeys } = await import('./view');
    expect(sweptKeys([r({ D: 12.7, d: 5.5, r: 3 }), r({ D: 12.7, d: 6, r: 3 })])).toEqual(['d']);
    expect(sweptKeys([r({ d: 5 })])).toEqual([]);
  });

  it('testRow: the case compared to the tests, with its label in a sweep', async () => {
    const { testRow } = await import('./view');
    const rows = [r({ d: 5.5 }), r({ d: 6.35 }, { peak_diff_pct: 0.3 }), r({ d: 7 })];
    expect(testRow(rows, 'peak_diff_pct')).toEqual({ row: rows[1], prefix: 'Durum 2 (tarama öncesi ölçüler): ' });
    expect(testRow([rows[1]], 'peak_diff_pct')).toEqual({ row: rows[1], prefix: '' });
    expect(testRow([rows[0], rows[2]], 'peak_diff_pct')).toBeNull();
  });
});
