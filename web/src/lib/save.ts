/** Raporu kaydet: the system "Save as" window with PDF and Word types (like MaterialFit), else a PDF download. */

export type ReportFmt = 'pdf' | 'docx';
type Writable = { write(data: Blob): Promise<void> | void; close(): Promise<void> | void };
type Picker = (opts: {
  suggestedName: string;
  types: { description: string; accept: Record<string, string[]> }[];
}) => Promise<{ name?: string; createWritable(): Promise<Writable> }>;

export interface SaveEnv {
  picker?: Picker;
  download?: (blob: Blob, name: string) => void;
}

const TYPES = [
  { description: 'PDF belgesi', accept: { 'application/pdf': ['.pdf'] } },
  { description: 'Word belgesi',
    accept: { 'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'] } },
];
const SLUG: Record<string, string> = { plate: 'plaka', tensile: 'cekme', notched: 'centikli' };

/** Same name as the server's report.file_stem: simlink_rapor_<şablon>_<klasör zamanı>. */
export function reportStem(folder: string): string {
  const m = /(\d{8}-\d{6}(?:-\d+)?)_(\w+)$/.exec(folder.replace(/[\/]+$/, '').split(/[\/]/).pop() ?? '');
  return m ? `simlink_rapor_${SLUG[m[2]] ?? m[2]}_${m[1]}` : 'simlink_rapor';
}

function browserDownload(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function defaultEnv(): SaveEnv {
  const w = typeof window === 'undefined' ? undefined : (window as unknown as { showSaveFilePicker?: Picker });
  return { picker: w?.showSaveFilePicker?.bind(w), download: browserDownload };
}

/** 'saved' (where the user chose), 'downloaded' (PDF to Downloads) or 'cancelled'. */
export async function saveReport(stem: string, fetchBlob: (fmt: ReportFmt) => Promise<Blob>,
    env: SaveEnv = defaultEnv()): Promise<'saved' | 'downloaded' | 'cancelled'> {
  if (env.picker) {
    let handle;
    try {
      handle = await env.picker({ suggestedName: `${stem}.pdf`, types: TYPES });
    } catch (e) {
      if (e instanceof DOMException && e.name === 'AbortError') return 'cancelled';
      throw e;
    }
    const fmt: ReportFmt = (handle.name ?? '').toLowerCase().endsWith('.docx') ? 'docx' : 'pdf';
    const blob = await fetchBlob(fmt);
    const out = await handle.createWritable();
    await out.write(blob);
    await out.close();
    return 'saved';
  }
  (env.download ?? browserDownload)(await fetchBlob('pdf'), `${stem}.pdf`);
  return 'downloaded';
}
