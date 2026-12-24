import { lang } from './i18n.svelte';
import type { AnalyzeReq, AverageReq } from '../material/lib/api';

export interface ErrorField { message: string; field: string }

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

export interface ParamSpec { name: string; label: string; unit: string; default: number; min: number; max: number }
export type TemplateKey = 'plate' | 'tensile' | 'notched' | 'flat';
export interface TemplateInfo {
  key: TemplateKey; title: string; explanation_md: string; main_output: string; params: ParamSpec[];
  /** values watched on every mesh next to the main output: [key, label, unit]; none for the plate */
  local_outputs?: [string, string, string][];
  mesh_dim?: number;
  /** what the reference is, the output compared to it and the limit of the warning */
  reference_label?: string; reference_output?: string; tolerance_pct?: number;
  /** every result column: [meaning, unit] */
  outputs?: Record<string, [string, string]>;
}
export type Mode = 'stress_strain' | 'force_extension';

export interface LoadInfo {
  file_id: string; name: string; columns: string[]; guess: [number, number];
}
/** the tested specimen, entered once in the Malzeme step; it fills the template boxes (mm) */
export interface Specimen {
  shape: 'round' | 'flat'; D: number | null; width: number | null; thickness: number | null;
  L0: number | null; Lc: number | null; R: number | null; Dg: number | null;
}
/** per template: box -> value (fills) or box -> why it stayed at its default (missing) */
export type PerTemplate<T> = Record<string, Record<string, T>>;
export interface MaterialInfo {
  /** which material the server holds; a run and a ters çözüm name the one this page shows */
  id: string;
  /** equal for the same material, also after a reload gave it a new id */
  digest?: string;
  E: number; nu: number; yield_stress: number; source: string; test_curve: [number, number][] | null;
  fills: PerTemplate<number>; missing: PerTemplate<string>;
}

/** What the Malzeme step shows, handed to the simulation: its analysis request (one specimen or the average) or its table. */
export type FitReq = ({ single: AnalyzeReq; average?: undefined; table?: undefined }
  | { average: AverageReq; single?: undefined; table?: undefined }
  | { table: { file_id: string; E: number; nu: number }; single?: undefined; average?: undefined })
  & { specimen?: Specimen | null };
/** the material of the fit; `extra`: names of the specimens an average was made of */
export type FitInfo = MaterialInfo & { extra: string[] | null };

/** a comparison test: force–elongation, [mm, N] */
export interface TestCurve { name: string; points: [number, number][] }
export interface Notch { D: number | null; d: number | null; r: number | null; Le: number | null }
export interface CompareReq { files: string[]; x_col: string; y_col: string; notch: Notch | null }
export interface CompareInfo { curves: TestCurve[]; pull: number | null; fills: PerTemplate<number>; missing: PerTemplate<string> }

export type Sweep = Record<string, [number, number, number]>;
export interface StudyReq { template: string; base: Record<string, number>; sweep: Sweep; sources?: Record<string, string>; fracture?: FractureReq | null; material_id?: string }
/** Çatlak başlangıcı card: find ε_f from the tests, or pull until the given ε_f */
export interface FractureReq { mode: 'test' | 'manual'; eps_f?: number | null }
export interface CaseCount { n: number; n_invalid: number; first_reason: string | null }

export type Status = 'tamam' | 'geçersiz' | 'hata' | 'yakınsamadı' | 'hedefe ulaşılamadı';
export interface CaseRow {
  params: Record<string, number>; status: Status; outputs: Record<string, any>;
  reference: number | null; ref_error_pct: number | null; mesh_change_pct: number | null;
  flags: string[]; message: string;
  /** kind (vonmises, deform, plastic) -> PNG name in the run folder */
  pictures?: Record<string, string>;
  /** 3D data file in the run folder (runScene); null or absent: only the pictures */
  scene?: string | null;
  /** every mesh solved (coarse → fine) and the one the outputs come from; absent in older runs */
  mesh?: MeshStep[];
  mesh_level?: number | null;
  /** watched values (main output or local) still moving more than 2 % between the last two meshes */
  unsettled?: string[];
  /** value on an infinitely fine mesh per watched key (3+ meshes) */
  richardson?: Record<string, number | null>;
  next_seconds?: number | null;
  /** "Ağı bir adım daha sıklaştır" may solve one more mesh for this case */
  can_refine?: boolean;
  refine_failed?: boolean;
  /** the finest mesh the button can reach is solved */
  at_limit?: boolean;
}
export interface MeshStep {
  level: number; n_elem: number | null; value: number | null;
  local?: Record<string, number | null>; seconds?: number; failed?: boolean;
}
export type JobState = 'boşta' | 'ANSYS açılıyor' | 'çözülüyor' | 'bitti' | 'durduruldu' | 'hata';
export const BUSY_STATES: JobState[] = ['ANSYS açılıyor', 'çözülüyor'];
/** error field of a 409: the server holds another material than this page (a second tab, a restart) */
export const OTHER_MATERIAL = 'material_id';
export interface JobStatus {
  state: JobState; i: number; n: number; rows: CaseRow[]; folder: string | null;
  error: string | null; template: string | null; stopping: boolean;
  /** a normal solve or "Ağı bir adım daha sıklaştır" */
  mode?: 'solve' | 'refine';
  /** test curve of the material this run used (tensile), not the one loaded now */
  test_curve?: [number, number][] | null;
  /** comparison tests of the run (notched) */
  test_curves?: TestCurve[];
  /** the other specimens of an averaged material (tensile, flat): [strain, MPa] */
  specimen_curves?: TestCurve[];
  /** Çatlak başlangıcı setting of this run; tests: where each test broke (strain, MPa) or (mm, N) */
  fracture?: { mode: 'test' | 'manual'; eps_f: number | null; tests: [number, number][] } | null;
  /** what the run was asked for (material: its digest); absent for a run opened from Geçmiş that did not keep it */
  inputs?: { base: Record<string, number>; sweep: Sweep; fracture: { mode: string; eps_f: number | null } | null; material: string | null };
  /** label of an old run opened from Geçmiş ("10 Ara 15:06"); null for the latest run */
  old?: string | null;
}

/** one run folder in the Geçmiş list */
export interface RunInfo {
  folder: string; name: string; label: string; template: TemplateKey | 'part';
  n: number; n_ok: number; summary: string; note: string;
}
/** the curves of a run drawn grey on the chart (Karşılaştır) */
export interface RunCurves { template: TemplateKey; label: string; curves: TestCurve[] }

async function call<T>(url: string, init?: RequestInit): Promise<T> {
  let r: Response;
  try {
    r = await fetch(url, init);
  } catch {
    throw new ApiError('Sunucuya ulaşılamadı. SimLink penceresini kapatıp yeniden aç.');
  }
  if (!r.ok) {
    let msg = `Sunucu hatası (${r.status}).`, field = 'genel';
    try {
      const e = (await r.json()).error;
      if (e) { msg = e.message; field = e.field; }
    } catch { /* gövde JSON değil */ }
    throw new ApiError(msg, field, r.status);
  }
  return r.json() as Promise<T>;
}

const post = <T>(url: string, body?: unknown) =>
  call<T>(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body ?? {}) });

export const templates = () => call<TemplateInfo[]>('/api/templates');
export function loadFile(file: File): Promise<LoadInfo> {
  const fd = new FormData();
  fd.append('file', file);
  return call<LoadInfo>('/api/material/load', { method: 'POST', body: fd });
}
export const fitMaterial = (req: FitReq) => post<FitInfo>('/api/material/fit', req);
export const setCompare = (req: CompareReq) => post<CompareInfo>('/api/compare', req);
export const countCases = (req: StudyReq) => post<CaseCount>('/api/cases', req);
export const startRun = (req: StudyReq) => post<JobStatus>('/api/run', req);
export const runStatus = () => call<JobStatus>('/api/run');
export const stopRun = () => post<{ ok: boolean }>('/api/run/stop');
export const refineRun = () => post<JobStatus>('/api/run/refine');
/** ANSYS result of one case as 3D data; arrays are base64 little-endian float32 (tris, edges: uint32) */
export interface SceneFile {
  v: 1; shape: 'revolve' | 'solid' | 'plane'; thickness: number | null; n_points: number;
  tris: string; edges: string; points: string; kinds: string[]; group?: string;
  /** per kind, the largest value of all frames (older files: of the last one) */
  max: Record<string, number>;
  /** i: index on outputs.curve (plate: one frame, 0); u: displacement, 3 per point */
  frames: { i: number; u: string; vonmises?: string; plastic?: string; deform?: string }[];
}
/** version: changes when a refine rewrote the file */
export const runScene = (name: string, folder: string, version = 0, signal?: AbortSignal) =>
  call<SceneFile>(`/api/run/scene/${name}?run=${encodeURIComponent(folder)}&v=${version}`, { signal });
export const listRuns = () => call<RunInfo[]>('/api/runs');
export const openRun = (folder: string) => post<JobStatus>('/api/runs/open', { folder });
export const backRun = () => post<JobStatus>('/api/runs/back');
export const revealRun = (folder: string) => post<{ ok: boolean }>('/api/runs/reveal', { folder });
export const runCurves = (folder: string) => call<RunCurves>(`/api/runs/curves?folder=${encodeURIComponent(folder)}`);

/** Which report formats this computer can make (PDF needs Edge). */
export const reportReady = () => call<{ pdf: boolean }>('/api/run/report/ready');

/** A file of the run on screen (`folder`), refused if the server shows another one by now; server errors become ApiError. */
async function runFile(url: string, field: string, failed: (status: number) => string): Promise<Blob> {
  let r: Response;
  try {
    r = await fetch(url);
  } catch {
    throw new ApiError('Sunucuya ulaşılamadı. SimLink penceresini kapatıp yeniden aç.');
  }
  if (!r.ok) {
    let msg = failed(r.status);
    try { msg = (await r.json()).error?.message ?? msg; } catch { /* gövde JSON değil */ }
    throw new ApiError(msg, field, r.status);
  }
  return r.blob();
}
export const csvBlob = (folder: string) =>
  runFile(`/api/run/csv?run=${encodeURIComponent(folder)}`, 'run', (n) => `Sunucu hatası (${n}).`);
/** The report as PDF or Word, in the language of the screen. */
export const reportBlob = (fmt: 'pdf' | 'docx', folder: string, of: 'run' | 'part' = 'run') =>
  runFile(`/api/${of}/report?fmt=${fmt}&lang=${lang()}&run=${encodeURIComponent(folder)}`, 'report', (n) => `Rapor hazırlanamadı (${n}).`);

/** ters çözüm: the search for the post-necking tail */
export interface FitBest { w: number; pct: number; settled: boolean; edge: boolean; worse?: boolean }
export interface CalibStatus {
  state: JobState; i: number; max: number; error: string | null;
  trials: { w: number; pct: number | null }[]; best: FitBest | null; old_pct: number | null;
  /** force–elongation [mm, kN] */
  old_fd: [number, number][]; new_fd: [number, number][]; test_fd: [number, number][];
  /** hardening tables [plastic strain, true stress MPa] */
  old_table: [number, number][]; new_table: [number, number][];
  folder: string | null; stale: boolean; stopping: boolean;
  /** the shape this inverse solve ran on */
  template: TemplateKey;
}
export type MaterialBasics = Omit<MaterialInfo, 'fills' | 'missing'>;
export const startCalib = (material_id?: string) => post<CalibStatus>('/api/calibrate', { material_id });
export const calibStatus = () => call<CalibStatus>('/api/calibrate');
export const stopCalib = () => post<{ ok: boolean }>('/api/calibrate/stop');
export const applyCalib = (material_id?: string) => post<MaterialBasics>('/api/calibrate/apply', { material_id });
export const CALIB_CSV_URL = '/api/calibrate/csv';
