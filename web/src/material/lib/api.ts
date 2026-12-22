import { lang } from '../../lib/i18n.svelte';

export interface ErrorField {
  message: string;
  field: string;
}

export class ApiError extends Error {
  field: string;
  status: number;
  constructor(message: string, field = 'genel', status = 0) {
    super(message);
    this.name = 'ApiError';
    this.field = field;
    this.status = status;
  }
}

export type Mode = 'stress_strain' | 'force_extension';

export interface LoadInfo {
  file_id: string;
  name: string;
  rows: number;
  columns: string[];
  guess: [number, number];
  /** Machine extension column (crosshead) to continue with when the extensometer stops; null: none found. */
  guess_x2: number | null;
  mode_guess: Mode;
  is_sample: boolean;
  defaults: { A0: number | null; L0: number | null };
  /** A0/L0 in `defaults` were read from the file's own header. */
  defaults_from_file?: boolean;
  /** The file's other specimens when the machine wrote several into one file; usually empty. */
  more?: LoadInfo[];
}

/** A Workbench hardening table the server keeps: rows are [plastic strain, true stress MPa]. */
export interface TableInfo {
  file_id: string;
  name: string;
  rows: [number, number][];
}

/** Same field names as the server's AnalyzeIn model. */
export interface AnalyzeReq {
  file_id: string;
  mode: Mode;
  x_col: string;
  y_col: string;
  A0: number | null;
  L0: number | null;
  nu: number;
  z_pct: number | null;
  alpha: number | null;
  range: [number, number] | null;
  x2_col: string | null;
  /** MPa; null: E is measured from the data. */
  E_fixed: number | null;
}

export interface SpecimenReq {
  file_id: string;
  mode: Mode;
  x_col: string;
  y_col: string;
  A0: number | null;
  L0: number | null;
  range: [number, number] | null;
  included: boolean;
  x2_col: string | null;
}

/** Same field names as the server's AverageIn model. */
export interface AverageReq {
  specimens: SpecimenReq[];
  E_fixed: number | null;
  nu: number;
  z_pct: number | null;
  alpha: number | null;
}

export type Req = AnalyzeReq | AverageReq;

/** One line of the specimen list. */
export interface Member {
  E: number | null;
  uts: number | null;
  warn: boolean;
  error: string | null;
}

export interface Note {
  text: string;
  kind: 'bilgi' | 'uyarı';
  area: 'genel' | 'uzatma';
}

/** Shape of server/serialize.py analysis_json; chart parts are typed loosely until the chart tasks. */
export interface AnalyzeResult {
  results: {
    E: number | null; r2: number | null; rp02: number | null; uts: number | null;
    ag: number | null; af: number | null; n: number | null;
    upper_yield: number | null; lower_yield: number | null;
    /** E was typed in by the user; E_measured is the slope the data itself gives. */
    E_fixed?: boolean; E_measured?: number | null;
    /** One specimen: how much E / Rp0.2 move when the E window shifts a little (MPa). */
    E_unc?: number | null; rp02_unc?: number | null;
    /** Where E comes from: the curve, the unloading slopes or the user. */
    E_source?: 'fit' | 'unload' | 'fixed';
    /** The record stops before the load clearly falls: UTS and elongations are lower bounds. */
    open_end?: boolean;
  };
  brittle: boolean;
  auto_range: [number, number];
  stress_max: number;
  nu?: number;
  charts: Record<string, any>;
  table: { eps: number; sigma: number; source: string }[];
  notes: Note[];
  /** Only for the average of several specimens. */
  stats?: { n_specimens: number; sd: Record<string, number | null> };
  members?: Member[];
}

async function parse<T>(res: Response): Promise<T> {
  if (res.ok) return (await res.json()) as T;
  throw await toError(res);
}

async function toError(res: Response): Promise<ApiError> {
  try {
    const body = await res.json();
    const e = body?.error;
    if (e && typeof e.message === 'string') return new ApiError(e.message, e.field ?? 'genel', res.status);
  } catch {
    /* fall through */
  }
  return new ApiError(`Sunucu hatası (${res.status}).`, 'genel', res.status);
}

async function send(url: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(url, init);
  } catch {
    throw new ApiError('Sunucuya ulaşılamadı.', 'genel', 0);
  }
}

const isAverage = (req: Req): req is AverageReq => 'specimens' in req;

const json = (req: Req | (Req & { title: string; lang: string })): RequestInit => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(req),
});

export async function load(file: File): Promise<LoadInfo> {
  const form = new FormData();
  form.append('file', file, file.name);
  return parse<LoadInfo>(await send('/api/mat/load', { method: 'POST', body: form }));
}

export async function sample(): Promise<LoadInfo> {
  return parse<LoadInfo>(await send('/api/mat/sample', { method: 'POST' }));
}

export async function loadTable(file: File): Promise<TableInfo> {
  const form = new FormData();
  form.append('file', file, file.name);
  return parse<TableInfo>(await send('/api/material/table', { method: 'POST', body: form }));
}

/** The same table again, for a saved work. */
export async function getTable(fileId: string): Promise<TableInfo> {
  return parse<TableInfo>(await send(`/api/material/table/${encodeURIComponent(fileId)}`, { method: 'GET' }));
}

export async function analyze(req: Req): Promise<AnalyzeResult> {
  return parse<AnalyzeResult>(await send(isAverage(req) ? '/api/mat/average' : '/api/mat/analyze', json(req)));
}

export async function exportCsv(req: Req): Promise<Blob> {
  const res = await send(isAverage(req) ? '/api/mat/average/csv' : '/api/mat/export/csv', json(req));
  if (!res.ok) throw await toError(res);
  return res.blob();
}

/** Excel workbook (in the language of the screen) with the results, settings, notes and (several specimens) one row per specimen. */
export async function exportSummary(req: Req, title: string): Promise<Blob> {
  const res = await send(isAverage(req) ? '/api/mat/average/summary' : '/api/mat/export/summary', json({ ...req, title, lang: lang() }));
  if (!res.ok) throw await toError(res);
  return res.blob();
}

export async function exportApdl(req: Req): Promise<string> {
  const body = await parse<{ text: string }>(await send(isAverage(req) ? '/api/mat/average/apdl' : '/api/mat/export/apdl', json(req)));
  return body.text;
}
