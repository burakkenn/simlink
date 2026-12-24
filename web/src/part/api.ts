import { ApiError, type CaseRow, type JobStatus, type SceneFile } from '../lib/api';
import type { LiveFile } from './live';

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
/** face or edge -> mm (simlink/part/resize.py) */
export type Sizes = Record<string, number>;
/** One size at several values; the keys change together */
export interface SweepOf { keys: string[]; values: number[] }
/** An edge that can be rounded */
export interface Edge { key: string; ends: [number[], number[]] }
/** The part with other sizes; made: faces of new roundings -> their key */
export interface PartForm extends PartView { edges: Edge[]; made: Record<string, string> }
export type Unit = 'N' | 'MPa';
/** n: square to the face, into the part; v: along `way`, in the file's axes */
export type Dir = 'n' | 'X' | 'Y' | 'Z' | 'v';
export interface Load { face: number; value: number; unit: Unit; dir: Dir; sign: number; way?: number[] | null }
/** E, sy: MPa; rho: g/cm³ */
export interface PartMaterial { E: number; nu: number; sy: number | null; rho: number | null; name: string }
/** the part's own weight, along an axis of the file */
export interface Weight { dir: 'X' | 'Y' | 'Z'; sign: number }
export interface Setup { material: PartMaterial; fixed: number[]; loads: Load[]; weight: Weight | null;
  /** an assembly: of every part, and the pairs that may part */
  materials?: PartMaterial[]; loose?: [number, number][];
  /** other than in the file */
  sizes?: Sizes; sweep?: SweepOf | null }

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
  mode?: 'solve' | 'refine' | 'beyond' | 'live'; stage?: 'load' | 'release' | 'limit' | 'ways' | null; beyond?: Beyond | null;
  /** Canlı dene was solved, on this mesh */
  live?: { level: number } | null;
  rows: PartRow[]; part?: { id: string; name: string; setup: Setup; thickness: number;
    /** of a range: the part at every size */
    cases?: { volume: number; thickness: number }[] } | null;
}

const AWAY = 'Sunucuya ulaşılamadı. SimLink penceresini kapatıp yeniden aç.';
async function call<T>(url: string, init?: RequestInit): Promise<T> {
  let r: Response;
  try {
    r = await fetch(url, init);
  } catch {
    throw new ApiError(AWAY);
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
export const partSizes = (id: string, sizes: Sizes) => post<PartForm>('/api/part/sizes', { id, sizes });
export const partReach = (id: string, sizes: Sizes, keys: string[]) => post<{ low: number; high: number }>('/api/part/reach', { id, sizes, keys });
export const partFits = (id: string, sizes: Sizes, keys: string[], values: number[]) => post<{ fits: boolean[] }>('/api/part/fits', { id, sizes, keys, values });
export async function stepBlob(id: string, sizes: Sizes): Promise<Blob> {
  const r = await fetch('/api/part/step', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id, sizes }) }).catch(() => null);
  if (!r) throw new ApiError(AWAY);
  if (!r.ok) throw new ApiError((await r.json().catch(() => null))?.error?.message ?? `Sunucu hatası (${r.status}).`);
  return r.blob();
}
export const runPart = (id: string, setup: Setup) => post<PartStatus>('/api/part/run', { id, ...setup });
export const partStatus = () => call<PartStatus>('/api/part/run');
export const stopPart = () => post<{ ok: boolean }>('/api/part/stop');
export const refinePart = () => post<PartStatus>('/api/part/refine');
export const beyondPart = (folder: string) => post<PartStatus>('/api/part/beyond', { folder });
export const beyondScene = (folder: string) => call<SceneFile>(`/api/part/beyond/scene?run=${encodeURIComponent(folder)}`);
export const livePart = (folder: string) => post<PartStatus>('/api/part/live', { folder });
export const liveData = (folder: string, version: number) => call<LiveFile>(`/api/part/live/data?run=${encodeURIComponent(folder)}&v=${version}`);
export const openPartRun = (folder: string) => post<PartStatus>('/api/part/runs/open', { folder });
export const partScene = (folder: string, version: number, i = 0) =>
  call<SceneFile>(`/api/part/scene?run=${encodeURIComponent(folder)}&v=${version}&i=${i}`);
