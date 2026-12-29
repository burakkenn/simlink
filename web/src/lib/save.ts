/** Raporu kaydet: the system "Save as" window with PDF and Word types (like MaterialFit), else a PDF download. */

import { t } from './i18n.svelte';

export type ReportFmt = 'pdf' | 'docx';
export type Writable = { write(data: Blob): Promise<void> | void; close(): Promise<void> | void; abort?(): Promise<void> | void };
type Handle = {
  name?: string;
  createWritable(): Promise<Writable>;
  getFile?(): Promise<File>;
  remove?(): Promise<void>;
};
type Picker = (opts: {
  suggestedName: string;
  types: { description: string; accept: Record<string, string[]> }[];
  excludeAcceptAllOption?: boolean;
}) => Promise<Handle>;

export interface SaveEnv {
  picker?: Picker;
  download?: (blob: Blob, name: string) => void;
}

const TYPES: { description: string; accept: Record<string, string[]> }[] = [
  { description: 'PDF belgesi', accept: { 'application/pdf': ['.pdf'] } },
  { description: 'Word belgesi',
    accept: { 'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'] } },
];
const SLUG: Record<string, string> = { plate: 'plaka', tensile: 'cekme', notched: 'centikli', flat: 'yassi', part: 'parca' };

/** Same name as the server's report.file_stem: simlink_rapor_<şablon>_<klasör zamanı>. */
export function reportStem(folder: string): string {
  const m = /(\d{8}-\d{6}(?:-\d+)?)_(\w+)$/.exec(folder.replace(/[/\\]+$/, '').split(/[/\\]/).pop() ?? '');
  return m ? `${t('simlink_rapor')}_${t(SLUG[m[2]] ?? m[2])}_${m[1]}` : t('simlink_rapor');
}

/** All of it or nothing: when the disk is full the file that was there stays as it was. */
export async function writeTo(handle: { createWritable(): Promise<Writable> }, blob: Blob): Promise<void> {
  const out = await handle.createWritable();
  try {
    await out.write(blob);
    await out.close();
  } catch (e) {
    try { await out.abort?.(); } catch { /* the error that matters is the first one */ }
    throw e;
  }
}

export function browserDownload(blob: Blob, name: string) {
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

export interface SaveResult { result: 'saved' | 'downloaded' | 'cancelled'; name: string }

/** The line under the button after a save: where the report went ('' when the user cancelled). */
export function savedText(r: SaveResult): string {
  if (r.result === 'saved') return `✔ Rapor kaydedildi: ${r.name}`;
  if (r.result === 'downloaded') return `✔ Rapor İndirilenler klasörüne indirildi: ${r.name}`;
  return '';
}

async function fill(handle: Handle, fetchBlob: () => Promise<Blob>): Promise<void> {
  let blob: Blob;
  try {
    blob = await fetchBlob();
  } catch (e) {
    try {
      if (handle.getFile && handle.remove && (await handle.getFile()).size === 0) await handle.remove();
    } catch { /* the error that matters is the first one */ }
    throw e;
  }
  await writeTo(handle, blob);
}

/**
 * 'saved' (where the user chose), 'downloaded' (PDF to Downloads) or 'cancelled', with the file name.
 * can.pdf false (no Edge on this computer): the window offers Word only.
 * The window may already have made the file when the user pressed Kaydet; if the report then fails, an empty file
 * is removed so nothing is left behind, and a file with content (never written yet) is left as it was.
 */
export async function saveReport(stem: string, fetchBlob: (fmt: ReportFmt) => Promise<Blob>,
    env: SaveEnv = defaultEnv(), can: { pdf: boolean } = { pdf: true }): Promise<SaveResult> {
  if (env.picker) {
    const types = (can.pdf ? TYPES : TYPES.slice(1)).map((x) => ({ ...x, description: t(x.description) }));
    let handle: Handle;
    const suggested = `${stem}.${can.pdf ? 'pdf' : 'docx'}`;
    try {
      handle = await env.picker({ suggestedName: suggested, types, excludeAcceptAllOption: true });
    } catch (e) {
      if (e instanceof DOMException && e.name === 'AbortError') return { result: 'cancelled', name: '' };
      throw e;
    }
    const fmt: ReportFmt = !can.pdf || (handle.name ?? '').toLowerCase().endsWith('.docx') ? 'docx' : 'pdf';
    await fill(handle, () => fetchBlob(fmt));
    return { result: 'saved', name: handle.name || suggested };
  }
  const name = `${stem}.${can.pdf ? 'pdf' : 'docx'}`;
  (env.download ?? browserDownload)(await fetchBlob(can.pdf ? 'pdf' : 'docx'), name);
  return { result: 'downloaded', name };
}

/** A STEP file: the "Save as" window, else a download. Its name; '' when the user cancelled.
 *  The window comes first: the browser only opens it within a few seconds of the press, and the file may take longer. */
export async function saveStep(suggested: string, fetchBlob: () => Promise<Blob>, env: SaveEnv = defaultEnv()): Promise<string> {
  if (!env.picker) {
    (env.download ?? browserDownload)(await fetchBlob(), suggested);
    return suggested;
  }
  let handle: Handle;
  try {
    handle = await env.picker({ suggestedName: suggested, types: [{ description: t('STEP dosyası'), accept: { 'application/step': ['.step', '.stp'] } }], excludeAcceptAllOption: true });
  } catch (e) {
    if (e instanceof DOMException && e.name === 'AbortError') return '';
    throw e;
  }
  await fill(handle, fetchBlob);
  return handle.name || suggested;
}
