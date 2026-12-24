import { ApiError, type CaseRow, type JobStatus, type SceneFile } from '../lib/api';

export type FaceKind = 'plane' | 'hole' | 'cylinder' | 'inner' | 'outer' | 'curved';
export interface Face { id: number; tags: number[]; kind: FaceKind; dims: number[]; area: number; normal: number[] | null; center: number[]; body?: number }
/** One solid of an assembly; same: the first one of its shape */
export interface Body { id: number; name: string; same: number; volume: number; area: number; size: number[] }
/** An opened part (simlink/part/mesher.py), mm, z up; points: base64 float32, tris and tri_face: uint32 */
export interface PartView {
  id: string; name: string; size: number[]; low: number[]; volume: number; area: number; faces: Face[];
  points: string; tris: string; tri_face: string;
  /** runs of before there were assemblies have none of these */
  bodies?: Body[]; pairs?: { a: number; b: number; area: number }[]; lapped?: boolean;
}
export type Unit = 'N' | 'MPa';
/** n: square to the face, into the part */
export type Dir = 'n' | 'X' | 'Y' | 'Z';
export interface Load { face: number; value: number; unit: Unit; dir: Dir; sign: number }
/** E, sy: MPa; rho: g/cm³ */
export interface PartMaterial { E: number; nu: number; sy: number | null; rho: number | null; name: string }
/** the part's own weight, along an axis of the file */
export interface Weight { dir: 'X' | 'Y' | 'Z'; sign: number }
export interface Setup { material: PartMaterial; fixed: number[]; loads: Load[]; weight: Weight | null;
  /** an assembly: of every part, and the pairs that may part */
  materials?: PartMaterial[]; loose?: [number, number][] }

export type Code = 'no_yield' | 'over' | 'sharp' | 'rough' | 'edge' | 'holds';
/** simlink/part/verdict.py */
export interface Say {
  code: Code; factor: number | null; yield: number | null; settled: boolean; edge_higher: boolean; all_near: boolean; large: boolean;
  /** an assembly: the number of the part the sentence is about, and every part */
  body?: number; edge?: number | null;
  bodies?: { code: Code; s: number; edge: number | null; yield: number | null; settled: boolean; factor: number | null }[];
}
/** simlink/part/beyond.py; limit: times the load, null: more than limit_tried */
export interface Beyond {
  code: 'breaks' | 'yields' | 'elastic'; limit: number | null; limit_by: 'collapse' | 'strain' | null; limit_tried: number; share: number;
  u_max: number; u_left: number | null; strain: number; yielded_pct: number; settled: boolean; curve: boolean; strain_limit: number; large: boolean;
  /** the strain limit is passed beside a fixed face */
  edge: boolean;
  /** per cent of the load in the last picture before it is let go */
  top: number;
}
export interface PartRow extends CaseRow { say?: Say }
export interface PartStatus extends Omit<JobStatus, 'rows' | 'mode'> {
  mode?: 'solve' | 'refine' | 'beyond'; stage?: 'load' | 'release' | 'limit' | null; beyond?: Beyond | null;
  rows: PartRow[]; part?: { id: string; name: string; setup: Setup; thickness: number } | null;
}

async function call<T>(url: string, init?: RequestInit): Promise<T> {
  let r: Response;
  try {
    r = await fetch(url, init);
  } catch {
    throw new ApiError('Sunucuya ulaşılamadı. SimLink penceresini kapatıp yeniden aç.');
  }
  if (r.ok) return r.json() as Promise<T>;
  const said = await r.json().then((b) => b.error, () => null);
  throw new ApiError(said?.message ?? `Sunucu hatası (${r.status}).`, said?.field, r.status);
}
const post = <T>(url: string, body: unknown = {}) =>
  call<T>(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

export function openPart(file: File): Promise<PartView> {
  const body = new FormData();
  body.append('file', file);
  return call('/api/part/open', { method: 'POST', body });
}
export const viewPart = (id: string) => call<PartView>(`/api/part/view/${id}`);
export const runPart = (id: string, setup: Setup) => post<PartStatus>('/api/part/run', { id, ...setup });
export const partStatus = () => call<PartStatus>('/api/part/run');
export const stopPart = () => post<{ ok: boolean }>('/api/part/stop');
export const refinePart = () => post<PartStatus>('/api/part/refine');
export const beyondPart = (folder: string) => post<PartStatus>('/api/part/beyond', { folder });
export const beyondScene = (folder: string) => call<SceneFile>(`/api/part/beyond/scene?run=${encodeURIComponent(folder)}`);
export const openPartRun = (folder: string) => post<PartStatus>('/api/part/runs/open', { folder });
export const partScene = (folder: string, version: number) =>
  call<SceneFile>(`/api/part/scene?run=${encodeURIComponent(folder)}&v=${version}`);
