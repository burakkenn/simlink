/** Saving an export: the system "Save as" window where the browser has one, else a plain download. */

import { t } from '../../lib/i18n.svelte';

type Writable = { write(data: Blob): Promise<void> | void; close(): Promise<void> | void };
type Picker = (opts: {
  suggestedName: string;
  types: { description: string; accept: Record<string, string[]> }[];
}) => Promise<{ createWritable(): Promise<Writable> }>;

export interface SaveEnv {
  picker?: Picker;
  download?: (blob: Blob, name: string) => void;
}

const clean = (s: string) =>
  s.replace(/[<>:"/\|?*\u0000-\u001f]+/g, '_').replace(/\s+/g, '_').replace(/^[._]+|[._]+$/g, '');
const fileStem = (fileName: string) =>
  clean(fileName.replace(/\s*#(\d+)$/, '_$1').replace(/\.[A-Za-z0-9]{1,5}(?=(_\d+)?$)/, ''));

/**
 * "<file name>_ansys.csv"; for the average "<first file>_ortalama_<n>_numune_ansys.csv".
 * A named work uses its name instead ("<name>_ansys.csv"); one specimen of a named group adds its file.
 */
export function csvName(fileName: string, averageOf?: number, title = '', oneOfGroup = false): string {
  return exportName('_ansys.csv', fileName, averageOf, title, oneOfGroup);
}

/** Same rule as csvName, for the Excel result summary: "<name>_ozet.xlsx". */
export function summaryName(fileName: string, averageOf?: number, title = '', oneOfGroup = false): string {
  return exportName(`${t('_ozet')}.xlsx`, fileName, averageOf, title, oneOfGroup);
}

function exportName(end: string, fileName: string, averageOf?: number, title = '', oneOfGroup = false): string {
  let stem = clean(title);
  if (stem) {
    if (oneOfGroup && fileStem(fileName)) stem += `_${fileStem(fileName)}`;
    return stem + end;
  }
  stem = fileStem(fileName);
  const mean = averageOf && averageOf > 1 ? t('_ortalama_{n}_numune', { n: averageOf }) : '';
  if (!stem) return `simlink${mean}${end === '_ansys.csv' ? '_malzeme.csv' : end}`;
  return stem + mean + end;
}

const TYPES: Record<string, { description: string; accept: Record<string, string[]> }> = {
  csv: { description: 'CSV dosyası', accept: { 'text/csv': ['.csv'] } },
  xlsx: { description: 'Excel dosyası',
    accept: { 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': ['.xlsx'] } },
};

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

/** 'saved' (to the place the user chose), 'downloaded' (Downloads folder) or 'cancelled'. */
export async function saveBlob(blob: Blob, name: string, env: SaveEnv = defaultEnv()):
    Promise<'saved' | 'downloaded' | 'cancelled'> {
  if (env.picker) {
    try {
      const type = TYPES[name.split('.').pop() ?? ''] ?? TYPES.csv;
      const handle = await env.picker({
        suggestedName: name,
        types: [{ ...type, description: t(type.description) }],
      });
      const out = await handle.createWritable();
      await out.write(blob);
      await out.close();
      return 'saved';
    } catch (e) {
      if (e instanceof DOMException && e.name === 'AbortError') return 'cancelled';
      throw e;
    }
  }
  (env.download ?? browserDownload)(blob, name);
  return 'downloaded';
}
