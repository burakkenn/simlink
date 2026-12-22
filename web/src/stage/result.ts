/** The ANSYS result of a case (simlink/scene3d.py) decoded, and its state at any point of the curve. */
import type { SceneFile } from '../lib/api';

export interface Frame { i: number; u: Float32Array; values: Record<string, Float32Array> }
/** As the file, but always upright: the pulled axis is y (the plate is pulled along x in ANSYS and is turned here). */
export interface Scene3D {
  shape: SceneFile['shape'];
  thickness: number | null;
  points: Float32Array;
  tris: Uint32Array;
  edges: Uint32Array;
  kinds: string[];
  max: Record<string, number>;
  frames: Frame[];
  /** what the displacement is multiplied by on screen; 1 except for the plate */
  exaggeration: number;
}

export const PLATE_WARP = 0.05; // the plate's largest move as a share of its length, as pictures.py draws it

function bytes(text: string): ArrayBuffer {
  const raw = atob(text), out = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
  return out.buffer;
}

/** Throws on a file that does not add up, so the caller can show the pictures instead. */
export function decodeScene(json: SceneFile): Scene3D {
  const n = json.n_points;
  const floats = (text: string | undefined, width: number) => {
    const a = new Float32Array(bytes(text ?? ''));
    if (a.length !== n * width) throw new Error('scene: wrong array length');
    return a;
  };
  const ids = (text: string, width: number) => {
    const a = new Uint32Array(bytes(text));
    if (a.length % width || a.some((i) => i >= n)) throw new Error('scene: wrong point number');
    return a;
  };
  if (json.v !== 1 || !json.frames.length) throw new Error('scene: unknown version or no frames');
  const points = floats(json.points, 3);
  const frames = json.frames.map((f) => ({
    i: f.i, u: floats(f.u, 3),
    values: Object.fromEntries(json.kinds.map((k) => [k, floats(f[k as 'vonmises'], 1)])),
  }));
  let exaggeration = 1;
  if (json.shape === 'plane') {
    [points, ...frames.map((f) => f.u)].forEach(upright);
    let top = 0, end = 0;
    const { u } = frames[frames.length - 1];
    for (let i = 0; i < u.length; i += 3) {
      top = Math.max(top, Math.hypot(u[i], u[i + 1], u[i + 2]));
      end = Math.max(end, Math.abs(points[i + 1]));
    }
    if (top > 0) exaggeration = (PLATE_WARP * 2 * end) / top;
  }
  return { shape: json.shape, thickness: json.thickness, points, tris: ids(json.tris, 3), edges: ids(json.edges, 2),
    kinds: json.kinds, max: json.max, frames, exaggeration };
}

/** A quarter turn about z, in place: x becomes y. */
function upright(a: Float32Array): void {
  for (let i = 0; i < a.length; i += 3) {
    const x = a[i];
    a[i] = -a[i + 1];
    a[i + 1] = x;
  }
}

/** The state at curve index `x` is (1 - f) · frame a + f · frame b; frame -1 is the unloaded body.
 *  The plate's single frame sits at index 0: there x is the load itself, 0..1. */
export function frameAt(scene: Scene3D, x: number): { a: number; b: number; f: number } {
  const { frames } = scene, last = frames.length - 1;
  if (last === 0 && frames[0].i === 0) return { a: -1, b: 0, f: Math.min(1, Math.max(0, x)) };
  if (x >= frames[last].i) return { a: last, b: last, f: 0 };
  if (x < frames[0].i) return { a: -1, b: 0, f: Math.max(0, x) / frames[0].i };
  let a = 0;
  while (frames[a + 1].i <= x) a++;
  return { a, b: a + 1, f: (x - frames[a].i) / (frames[a + 1].i - frames[a].i) };
}

/** Writes the displacement to draw (mm) and value / max of `kind` (0..1) at curve index `x` into `u` and `v`. */
export function poseAt(scene: Scene3D, kind: string, x: number, u: Float32Array, v: Float32Array): void {
  const { a, b, f } = frameAt(scene, x);
  const A = scene.frames[a], B = scene.frames[b], k = scene.exaggeration;
  for (let i = 0; i < u.length; i++) u[i] = k * ((A ? A.u[i] * (1 - f) : 0) + B.u[i] * f);
  const va = A?.values[kind], vb = B.values[kind], top = scene.max[kind];
  if (!vb || !(top > 0)) { v.fill(0); return; }
  for (let i = 0; i < v.length; i++) {
    v[i] = Math.min(1, Math.max(0, ((va ? va[i] * (1 - f) : 0) + vb[i] * f) / top));
  }
}
