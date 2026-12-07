import { describe, it, expect, vi } from 'vitest';
import { reportStem, saveReport } from './save';

const handle = (name: string, sink: { data?: Blob }) => ({
  name,
  createWritable: async () => ({ write: async (b: Blob) => { sink.data = b; }, close: async () => {} }),
});

describe('saveReport', () => {
  it('writes Word when the chosen name ends .docx, PDF otherwise', async () => {
    for (const [name, fmt] of [['r.docx', 'docx'], ['r.pdf', 'pdf'], ['rapor', 'pdf']] as const) {
      const sink: { data?: Blob } = {};
      const fetchBlob = vi.fn(async (f: string) => new Blob([f]));
      const picker = vi.fn(async () => handle(name, sink));
      expect(await saveReport('simlink_rapor_cekme_1', fetchBlob, { picker })).toBe('saved');
      expect(fetchBlob).toHaveBeenCalledWith(fmt);
      expect(await sink.data!.text()).toBe(fmt);
      const opts = (picker.mock.calls[0] as unknown as [any])[0];
      expect(opts.suggestedName).toBe('simlink_rapor_cekme_1.pdf');
      expect(opts.types.map((t: any) => t.description)).toEqual(['PDF belgesi', 'Word belgesi']);
    }
  });

  it('cancel fetches nothing', async () => {
    const fetchBlob = vi.fn();
    const picker = vi.fn(async () => { throw new DOMException('x', 'AbortError'); });
    expect(await saveReport('s', fetchBlob, { picker })).toBe('cancelled');
    expect(fetchBlob).not.toHaveBeenCalled();
  });

  it('without the Save-as window downloads the PDF', async () => {
    const download = vi.fn();
    expect(await saveReport('s', async () => new Blob(['p']), { download })).toBe('downloaded');
    expect(download.mock.calls[0][1]).toBe('s.pdf');
  });
});

describe('reportStem', () => {
  it('mirrors the server name', () => {
    expect(reportStem(String.raw`C:\Users\pc\Documents\SimLink\runs\20261207-230002_tensile`)).toBe('simlink_rapor_cekme_20261207-230002');
    expect(reportStem('C:/x/20261207-230002-2_notched')).toBe('simlink_rapor_centikli_20261207-230002-2');
    expect(reportStem('C:/x/garip')).toBe('simlink_rapor');
  });
});
