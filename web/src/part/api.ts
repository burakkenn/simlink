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
export interface Load { face: number; value: number; unit: Unit; dir: Dir; sign: number; way?: number[] | null; /** mm, by how much a pin in this hole is thinner than it */ play?: number | null }
/** E, sy: MPa; rho: g/cm³ */
export interface PartMaterial { E: number; nu: number; sy: number | null; rho: number | null; name: string }
/** the part's own weight, along an axis of the file */
export interface Weight { dir: 'X' | 'Y' | 'Z'; sign: number }
export interface Setup { material: PartMaterial; fixed: number[]; loads: Load[]; weight: Weight | null;
  /** an assembly: of every part, and the pairs that may part */
  materials?: PartMaterial[]; loose?: [number, number][];
  /** other than in the file */
  sizes?: Sizes; sweep?: SweepOf | null }

export type Code = 'no_yield' | 'over' | 'sharp' | 'rough' | 'edge' | 'holds' | 'bent' | 'close';
/** simlink/part/verdict.py */
export interface Say {
  code: Code; factor: number | null; yield: number | null; settled: boolean; edge_higher: boolean; all_near: boolean; large: boolean;
  /** times the load at which it buckles, null: not before it yields; buckle_ok: false where that could not be found out, null in an old run */
  buckle?: number | null; buckle_ok?: boolean | null;
  /** the factor is the one against buckling */
  by_buckle?: boolean;
  /** an inner corner without a rounding that carries enough to matter */
  corner?: 'flat' | 'round' | null;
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
/** simlink/part/doctor.py: one size of the part; old and new in mm: a radius, a diameter, or how far two faces are apart */
export interface Change {
  what: 'round' | 'edge' | 'wall' | 'extent' | 'hole' | 'shaft'; keys: string[]; face: number; old: number; new: number; axis: number[] | null;
}
export interface Tried { changes: Change[]; sizes: Sizes; volume: number; s: number; u: number; code: Code | null; factor: number | null; settled: boolean | null; edge_higher: boolean | null; buckle?: number | null }
export interface DoctorFile {
  stamp: number; yield: number; weak: { face: Face; sharp: boolean; wall: number | null }; before: Tried; tries: Tried[];
  /** changes that did not fit or could not be solved; whole: it was not stopped */
  left_out: number; whole: boolean; seconds: number; keep?: Change['what'][];
}
export type Dim = { kind: 'v' | 'h' | 'len' | 'wide'; at: number; a: number; b: number; size: number }
  | { kind: 'r'; x: number; y: number; dx: number; dy: number; size: number; round: boolean };
export type Loops = number[][][];
/** simlink/part/sketch.py */
export interface Drawing { old: Loops; new: Loops; plus: Loops; minus: Loops; dims: [Dim[], Dim[]]; box: number[]; from: 'side' | 'top' }
export interface DoctorShape { view: Omit<PartView, 'id' | 'name'>; add: string | null; gone: string | null; draw: Drawing | null; spots: number[][][] }
export interface PartRow extends CaseRow { say?: Say }
/** simlink/part/many.py: a size, a bit smaller and a bit larger, and the highest stress at each */
export type SolvedSize = Change & { at: number[]; s: number[]; settled: boolean };
export interface PartStatus extends Omit<JobStatus, 'rows' | 'mode'> {
  mode?: 'solve' | 'refine' | 'beyond' | 'live' | 'doctor' | 'many';
  /** of Parça doktoru: 'doctor 3 12', the third change of twelve */
  stage?: string | null; beyond?: Beyond | null;
  /** Canlı dene was solved, on this mesh */
  live?: { level: number } | null;
  /** Parça doktoru is done, for the result with this stress */
  doctor?: { stamp: number; n: number; s: number } | null;
  /** 1000 parça: what a size does to the highest stress, for the result with this stress */
  many?: { stamp: number; s: number; sizes: SolvedSize[]; left_out: number } | null;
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
export const manyPart = (folder: string) => post<PartStatus>('/api/part/many', { folder });
/** keep: kinds of sizes that stay as they are */
export const doctorPart = (folder: string, keep: Change['what'][] = []) => post<PartStatus>('/api/part/doctor', { folder, keep });
const ofDoctor = <T>(what: string) => (folder: string, stamp: number, i = 0) => call<T>(`/api/part/doctor${what}?run=${encodeURIComponent(folder)}&v=${stamp}&i=${i}`);
export const doctorList = ofDoctor<DoctorFile>('');
export const doctorShape = ofDoctor<DoctorShape>('/shape');
export const doctorScene = ofDoctor<SceneFile>('/scene');
export const openPartRun = (folder: string) => post<PartStatus>('/api/part/runs/open', { folder });
export const partScene = (folder: string, version: number, i = 0) =>
  call<SceneFile>(`/api/part/scene?run=${encodeURIComponent(folder)}&v=${version}&i=${i}`);
