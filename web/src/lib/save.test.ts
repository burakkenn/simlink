import { afterEach, describe, it, expect, vi } from 'vitest';
import { csvBlob, reportBlob } from './api';
import { reportStem, saveReport, saveStep, savedText } from './save';

const handle = (name: string, sink: { data?: Blob }) => ({
  name,
  createWritable: async () => ({ write: async (b: Blob) => { sink.data = b; }, close: async () => {} }),
});

describe('the files of a run', () => {
  afterEach(() => vi.unstubAllGlobals());
  it('name the run on screen, and a refusal is an error with the words of the server', async () => {
    const asked: string[] = [];
    vi.stubGlobal('fetch', async (url: string) => {
      asked.push(url);
      return asked.length < 3 ? new Response('x') : new Response(JSON.stringify({ error: { message: 'açık değil', field: 'run' } }), { status: 404 });
    });
    await csvBlob('C:/r/a b');
    await reportBlob('pdf', 'C:/r/a b');
    expect(asked[0]).toBe('/api/run/csv?run=C%3A%2Fr%2Fa%20b');
    expect(asked[1]).toContain('&run=C%3A%2Fr%2Fa%20b');
    await expect(csvBlob('x')).rejects.toThrow('açık değil');
    await expect(reportBlob('docx', 'x')).rejects.toThrow('açık değil');
  });
});

describe('saveReport', () => {
  it('writes Word when the chosen name ends .docx, PDF otherwise', async () => {
    for (const [name, fmt] of [['r.docx', 'docx'], ['r.pdf', 'pdf'], ['rapor', 'pdf']] as const) {
      const sink: { data?: Blob } = {};
      const fetchBlob = vi.fn(async (f: string) => new Blob([f]));
      const picker = vi.fn(async () => handle(name, sink));
      expect(await saveReport('simlink_rapor_cekme_1', fetchBlob, { picker })).toEqual({ result: 'saved', name });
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
    expect(await saveReport('s', fetchBlob, { picker })).toEqual({ result: 'cancelled', name: '' });
    expect(fetchBlob).not.toHaveBeenCalled();
  });

  it('without the Save-as window downloads the PDF', async () => {
    const download = vi.fn();
    expect(await saveReport('s', async () => new Blob(['p']), { download })).toEqual({ result: 'downloaded', name: 's.pdf' });
    expect(download.mock.calls[0][1]).toBe('s.pdf');
  });
});

describe('reportStem', () => {
  it('flat runs are yassi', () => {
    expect(reportStem('20261209-101010_flat')).toBe('simlink_rapor_yassi_20261209-101010');
  });
  it('mirrors the server name', () => {
    expect(reportStem(String.raw`C:\Users\pc\Documents\SimLink\runs\20261207-230002_tensile`)).toBe('simlink_rapor_cekme_20261207-230002');
    expect(reportStem('C:\\x\\20261207-230002-2_notched\\')).toBe('simlink_rapor_centikli_20261207-230002-2');
    expect(reportStem('C:/x/garip')).toBe('simlink_rapor');
  });
});

describe('saveReport safety', () => {
  it('offers only Word when PDF cannot be made, and never "All files"', async () => {
    const sink: { data?: Blob } = {};
    const picker = vi.fn(async () => handle('r.docx', sink));
    await saveReport('s', async () => new Blob(['w']), { picker }, { pdf: false });
    const opts = (picker.mock.calls[0] as unknown as [any])[0];
    expect(opts.types.map((t: any) => t.description)).toEqual(['Word belgesi']);
    expect(opts.suggestedName).toBe('s.docx');
    expect(opts.excludeAcceptAllOption).toBe(true);
  });

  it('a failed download removes the empty file the window made, then reports the error', async () => {
    const remove = vi.fn(async () => {});
    const h = { name: 'r.pdf', remove, getFile: async () => new File([], 'r.pdf'), createWritable: vi.fn() };
    const picker = vi.fn(async () => h);
    await expect(saveReport('s', async () => { throw new Error('PDF olmadı'); }, { picker })).rejects.toThrow('PDF olmadı');
    expect(remove).toHaveBeenCalled();
    expect(h.createWritable).not.toHaveBeenCalled();
  });

  it('a failed download leaves a non-empty chosen file alone', async () => {
    const remove = vi.fn(async () => {});
    const h = { name: 'r.pdf', remove, getFile: async () => new File(['eski'], 'r.pdf'), createWritable: vi.fn() };
    await expect(saveReport('s', async () => { throw new Error('x'); }, { picker: async () => h })).rejects.toThrow('x');
    expect(remove).not.toHaveBeenCalled();
  });
});

describe('saveStep', () => {
  it('asks where first, then makes the file; cancelled: makes nothing', async () => {
    const order: string[] = [], sink: { data?: Blob } = {};
    const make = async () => { order.push('make'); return new Blob(['s']); };
    expect(await saveStep('a.step', make, { picker: async () => { order.push('ask'); return handle('b.step', sink); } })).toBe('b.step');
    expect(order).toEqual(['ask', 'make']);
    expect(await sink.data!.text()).toBe('s');
    expect(await saveStep('a.step', make, { picker: async () => { throw new DOMException('x', 'AbortError'); } })).toBe('');
    expect(order).toHaveLength(2);
  });
  it('a file that cannot be made leaves no empty one behind', async () => {
    const remove = vi.fn(async () => {}), h = { name: 'b.step', remove, getFile: async () => new File([], 'b'), createWritable: vi.fn() };
    await expect(saveStep('a.step', async () => { throw new Error('olmadı'); }, { picker: async () => h })).rejects.toThrow('olmadı');
    expect(remove).toHaveBeenCalled();
  });
  it('a full disk: the half-written file is thrown away and the error is said', async () => {
    const abort = vi.fn(async () => {}), full = { name: 'b', createWritable: async () => ({ write: async () => { throw new Error('disk dolu'); }, close: vi.fn(), abort }) };
    await expect(saveStep('a.step', async () => new Blob(['s']), { picker: async () => full })).rejects.toThrow('disk dolu');
    await expect(saveReport('s', async () => new Blob(['s']), { picker: async () => full })).rejects.toThrow('disk dolu');
    expect(abort).toHaveBeenCalledTimes(2);
  });
});

describe('savedText', () => {
  it('says where the report went', () => {
    expect(savedText({ result: 'saved', name: 'r.pdf' })).toBe('✔ Rapor kaydedildi: r.pdf');
    expect(savedText({ result: 'downloaded', name: 's.pdf' })).toBe('✔ Rapor İndirilenler klasörüne indirildi: s.pdf');
    expect(savedText({ result: 'cancelled', name: '' })).toBe('');
  });
});
