import { describe, it, expect, vi } from 'vitest';
import { csvName, saveBlob, summaryName } from './save';

describe('csvName', () => {
  it('uses the loaded file name', () => {
    expect(csvName('Tensile_B_01.lis')).toBe('Tensile_B_01_ansys.csv');
    expect(csvName('ornek_celik.csv')).toBe('ornek_celik_ansys.csv');
  });
  it('a specimen of a multi-specimen file keeps its number', () => {
    expect(csvName('t0036_01.csv #2')).toBe('t0036_01_2_ansys.csv');
  });
  it('the average says so', () => {
    expect(csvName('Zx2.csv', 3)).toBe('Zx2_ortalama_3_numune_ansys.csv');
  });
  it('characters Windows refuses are replaced', () => {
    expect(csvName('a:b?c.csv')).toBe('a_b_c_ansys.csv');
    expect(csvName('x.csv', undefined, 'S355\\Test')).toBe('S355_Test_ansys.csv');
  });
  it('a named work uses its name', () => {
    expect(csvName('Zx2.csv', 5, 'CuZn21Si3P B serisi')).toBe('CuZn21Si3P_B_serisi_ansys.csv');
    expect(csvName('Al.csv', undefined, 'Al 6061.T6')).toBe('Al_6061.T6_ansys.csv');
    expect(csvName('B_02.lis', undefined, 'B serisi', true)).toBe('B_serisi_B_02_ansys.csv');
    expect(csvName('x.csv', undefined, '   ')).toBe('x_ansys.csv');
  });
  it('no name falls back to a fixed one', () => {
    expect(csvName('')).toBe('simlink_malzeme.csv');
    expect(summaryName('')).toBe('simlink_ozet.xlsx');
    expect(csvName('', 3)).toBe('simlink_ortalama_3_numune_malzeme.csv');
  });
});

describe('summaryName', () => {
  it('follows the CSV rule with its own ending', () => {
    expect(summaryName('Tensile_B_01.lis')).toBe('Tensile_B_01_ozet.xlsx');
    expect(summaryName('Zx2.csv', 3)).toBe('Zx2_ortalama_3_numune_ozet.xlsx');
    expect(summaryName('x.csv', 5, 'PP numuneleri')).toBe('PP_numuneleri_ozet.xlsx');
  });
});

describe('saveBlob', () => {
  const blob = new Blob(['a,b']);

  it('asks where to save with the suggested name and writes the file', async () => {
    const write = vi.fn(), close = vi.fn();
    const picker = vi.fn().mockResolvedValue({ createWritable: async () => ({ write, close }) });
    expect(await saveBlob(blob, 'x_ansys.csv', { picker })).toBe('saved');
    expect(picker.mock.calls[0][0].suggestedName).toBe('x_ansys.csv');
    expect(picker.mock.calls[0][0].types[0].description).toBe('CSV dosyası');
    expect(write).toHaveBeenCalledWith(blob);
    expect(close).toHaveBeenCalled();
  });

  it('closing the window is not an error', async () => {
    const picker = vi.fn().mockRejectedValue(new DOMException('no', 'AbortError'));
    expect(await saveBlob(blob, 'x.csv', { picker })).toBe('cancelled');
  });

  it('without a save window the browser download is used', async () => {
    const download = vi.fn();
    expect(await saveBlob(blob, 'x.csv', { picker: undefined, download })).toBe('downloaded');
    expect(download).toHaveBeenCalledWith(blob, 'x.csv');
  });

  it('an Excel name gets the Excel file type', async () => {
    const picker = vi.fn().mockResolvedValue({ createWritable: async () => ({ write: vi.fn(), close: vi.fn() }) });
    await saveBlob(blob, 'x_ozet.xlsx', { picker });
    expect(picker.mock.calls[0][0].types[0].accept).toHaveProperty(
      'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', ['.xlsx']);
  });
});
