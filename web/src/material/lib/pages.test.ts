import { afterEach, describe, expect, it } from 'vitest';
import { showLang } from '../../lib/i18n.svelte';
import { errorPage, matPages, matRow, type MatView } from './pages';

const view = (over: Record<string, unknown> = {}): MatView => ({
  table: null, multi: false, isAverage: false, error: null, specimens: [], mixed: () => false,
  inputs: { mode: 'stress_strain', shape: 'round', D: null, width: null, A0: null, range: null, E_fixed: null },
  result: { brittle: false, auto_range: [35, 174], results: { upper_yield: null, lower_yield: null } }, ...over,
}) as unknown as MatView;
const text = (page: Parameters<typeof matRow>[0], v: MatView) => matRow(page, v).text;

afterEach(() => showLang('tr'));

describe('rows of Malzeme', () => {
  it('a loaded table has only its own rows', () => {
    expect(matPages(view())).toEqual(['file', 'range', 'samples', 'workbench', 'all']);
    expect(matPages(view({ table: { rows: [] } }))).toEqual(['file']);
  });
  it('the specimen: shape and main size, else A₀, else that nothing is entered', () => {
    const i = view().inputs;
    expect(text('file', view())).toBe('ölçü girilmedi');
    expect(text('file', view({ inputs: { ...i, D: 10 } }))).toBe('yuvarlak, 10 mm');
    expect(text('file', view({ inputs: { ...i, shape: 'flat', width: 12.7 } }))).toBe('yassı, 12,7 mm');
    expect(text('file', view({ inputs: { ...i, mode: 'force_extension', A0: 78.53981 } }))).toBe('yuvarlak, A₀ 78,54 mm²');
    expect(text('file', view({ mixed: (k: string) => k === 'D' }))).toBe('numuneye göre');
    expect(text('file', view({ inputs: { ...i, mode: 'force_extension' }, mixed: (k: string) => k === 'A0' }))).toBe('numuneye göre');
  });
  it('the range: automatic, typed, fixed E, average', () => {
    const i = view().inputs;
    expect(text('range', view())).toBe('otomatik, 35–174 MPa');
    expect(text('range', view({ inputs: { ...i, range: [40, 160] } }))).toBe('40–160 MPa');
    expect(text('range', view({ inputs: { ...i, E_fixed: 205.5 } }))).toBe('sabit, 205,5 GPa');
    expect(text('range', view({ isAverage: true }))).toBe('numuneye göre');
    expect(text('range', view({ result: null }))).toBe('otomatik');
  });
  it('counts, in both languages', () => {
    expect([text('samples', view()), text('samples', view({ multi: true, specimens: [1, 2, 3] })), text('all', view())]).toEqual(['1 test', '3 test', '6 değer']);
    showLang('en');
    expect([text('samples', view()), text('samples', view({ multi: true, specimens: [1, 2, 3] })), text('all', view())]).toEqual(['1 test', '3 tests', '6 values']);
  });
  it('the row behind which something must be corrected says so', () => {
    const v = view({ error: { field: 'range', message: 'x' } });
    expect(matRow('range', v)).toEqual({ text: 'hatalı', bad: true });
    expect(matRow('file', v).bad).toBe(false);
    expect([errorPage('E_fixed'), errorPage('A0'), errorPage('nu'), errorPage('genel'), errorPage('read')]).toEqual(['range', 'file', 'file', null, null]);
  });
});
