import { afterEach, describe, expect, it } from 'vitest';
import type { CaseRow, MeshStep } from './api';
import { showLang } from './i18n.svelte';
import { judge, verdict } from './verdict';

const step = (level: number, over: Partial<MeshStep> = {}): MeshStep => ({ level, n_elem: 100 * 4 ** level, value: 1, local: { seqv_max: 1, epeq_max: 1 }, ...over });
const row = (outputs: Record<string, unknown>, over: Partial<CaseRow> = {}): CaseRow => ({ params: { d: 5 }, status: 'tamam', outputs, reference: null,
  ref_error_pct: null, mesh_change_pct: 0.1, flags: [], message: '', mesh: [step(0), step(1)], mesh_level: 1, ...over });
const F = { F_max: 24130 };

afterEach(() => showLang('tr'));

describe('verdict', () => {
  it('without a test: only the peak force', () => {
    expect(verdict(row(F), 'notched')).toBe('Tepe kuvvet 24,13 kN.');
  });
  it('with tests: the difference too, never with a sign', () => {
    expect(verdict(row({ ...F, peak_diff_pct: 0.75 }), 'notched')).toBe('Tepe kuvvet 24,13 kN. Test ortalamasından %0,75 farklı.');
    expect(verdict(row({ ...F, peak_diff_pct: -0.75 }), 'notched')).toBe('Tepe kuvvet 24,13 kN. Test ortalamasından %0,75 farklı.');
  });
  it('a smooth specimen is compared to the test curve and its UTS', () => {
    expect(verdict(row({ F_max: 39740, max_diff_pct: 1.234, uts_diff_pct: -0.3 }), 'tensile'))
      .toBe('Tepe kuvvet 39,74 kN. Akma ile UTS arasında test eğrisinden en çok %1,23 farklı, UTS farkı %0,3.');
    expect(verdict(row({ F_max: 39740, max_diff_pct: 1.2, uts_diff_pct: null }), 'flat'))
      .toBe('Tepe kuvvet 39,74 kN. Akma ile UTS arasında test eğrisinden en çok %1,2 farklı; UTS karşılaştırılmadı.');
  });
  it('the plate is compared to the hand formula', () => {
    expect(verdict(row({ kt_net: 2.512 }, { reference: 2.5, ref_error_pct: 0.48, mesh: [step(0, { local: {} }), step(1, { local: {} })] }), 'plate'))
      .toBe('Delik kenarındaki en yüksek gerilme, net kesitteki ortalamanın 2,512 katı. Heywood hesabından %0,48 farklı.');
  });
  it('speaks English with a decimal point', () => {
    showLang('en');
    expect(verdict(row({ ...F, peak_diff_pct: 0.75 }), 'notched')).toBe('Peak force 24.13 kN. 0.75% from the test mean.');
  });
});

describe('what is wrong is always said', () => {
  const warned = (r: CaseRow, key: 'plate' | 'notched' | 'tensile' = 'notched') => {
    const { warn } = judge(r, key);
    expect(warn.length).toBeGreaterThan(0);
    for (const w of warn) expect(verdict(r, key)).toContain(w);
    return warn.join(' ');
  };
  it('a partial curve: what was solved, why it stopped, and what the comparison covers', () => {
    const r = row({ ...F, peak_diff_pct: 2 }, { status: 'yakınsamadı', message: 'Çözüm yakınsamadı; eğrinin çözülebilen kısmı kaydedildi.', mesh: [], mesh_level: null });
    expect(judge(r, 'notched').main).toBe('Çözülen kısımda en yüksek kuvvet 24,13 kN. Test ortalamasından %2 farklı.');
    expect(warned(r)).toBe('Çözüm yakınsamadı; eğrinin çözülebilen kısmı kaydedildi. Bu eğri yarım kaldı; karşılaştırma yalnızca çözülen kısım içindir.');
    expect(warned({ ...r, message: '', outputs: F })).toBe('Bu eğri yarım kaldı.');
  });
  it('a case without a result carries its message', () => {
    for (const status of ['hata', 'geçersiz', 'yakınsamadı'] as const) {
      const r = row({}, { status, message: 'Geçersiz: neden.', mesh: [] });
      expect(judge(r, 'notched').main).toBe('Bu durumun sonucu yok.');
      expect(warned(r)).toBe('Geçersiz: neden.');
    }
  });
  it.each([
    [['ağ yetersiz'], {}, 'Ağ: F_max 2. adımda da oturmadı. Bu sayıya henüz güvenme.'],
    [['ağ yakınsamadı'], {}, 'Ağ: 3. adım çözülemedi, 2. ağ kullanıldı.'],
    [['yerel değer oturmadı'], { unsettled: ['seqv_max'] }, 'Yerel gerilme ve gerinim ağla hâlâ değişiyor; bu değerlere henüz güvenme.'],
    [['referanstan sapma'], { ref_error_pct: 7.5 }, 'Referanstan %7,5 sapıyor; bu, beklenenden fazla.'],
    [['başka bir uyarı'], {}, 'başka bir uyarı'],
  ])('flags %j', (flags, over, text) => {
    expect(warned(row(F, { flags, ...over }))).toBe(text);
  });
  it('several flags are all said', () => {
    expect(judge(row(F, { flags: ['ağ yetersiz', 'yerel değer oturmadı', 'referanstan sapma'], ref_error_pct: 9 }), 'notched').warn).toHaveLength(3);
  });
  it('a change that could not be measured is not "settled"', () => {
    const r = row(F, { mesh: [step(0), step(1, { local: { seqv_max: 1, epeq_max: null } })] });
    expect(warned(r)).toBe('Bazı değerlerin ağla oturup oturmadığı bilinmiyor.');
    // a flag that is not about the mesh does not hide it; one that is says it already
    expect(warned({ ...r, flags: ['referanstan sapma'] })).toContain('bilinmiyor');
    expect(warned({ ...r, flags: ['ağ yetersiz'] })).not.toContain('bilinmiyor');
  });
  it('a refinement that failed or was interrupted', () => {
    expect(warned(row(F, { refine_failed: true }))).toBe('3. ağ çözülemedi; sonuçlar 2. ağdan.');
    expect(warned(row(F, { message: 'Ağ sıklaştırma yarıda kesildi; bu durum önceki ağda kaldı.' }))).toContain('yarıda kesildi');
  });
  it('nothing wrong: nothing said', () => {
    expect(judge(row(F), 'notched').warn).toEqual([]);
  });
});
