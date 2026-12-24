/** The part as the stage draws it: mm, its middle at the origin, y up (the file has z up). */
import { Triangle, Vector3 } from 'three';
import type { Scene3D } from '../stage/result';
import type { Dir, Face, Load, PartView, Weight } from './api';

export interface PartShape {
  /** every face has points of its own, so its edges stay sharp */
  position: Float32Array;
  index: Uint32Array;
  /** face id of every triangle and of every point */
  triFace: Uint32Array;
  pointFace: Uint32Array;
  /** middle of the bounding box in the file's coordinates */
  middle: number[];
  /** half of the bounding box, y up */
  half: [number, number, number];
  diagonal: number;
  /** the opened file it belongs to */
  of: string;
}

function bytes(text: string): ArrayBuffer {
  const raw = atob(text), out = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
  return out.buffer;
}

/** z up to y up, in place */
function upright(a: Float32Array, middle: number[] = [0, 0, 0]): Float32Array {
  for (let i = 0; i < a.length; i += 3) {
    const x = a[i] - middle[0], y = a[i + 1] - middle[1], z = a[i + 2] - middle[2];
    a[i] = x; a[i + 1] = z; a[i + 2] = -y;
  }
  return a;
}

/** Loose triangles of the file, on the stage */
export const solidOf = (s: string, middle: number[]): Float32Array => upright(new Float32Array(bytes(s)), middle);

/** `at`: drawn where and as large as this one, so that the part does not jump while its sizes change */
export function decodePart(v: PartView, at: PartView = v): PartShape {
  const middle = at.size.map((s, i) => at.low[i] + s / 2);
  const points = upright(new Float32Array(bytes(v.points)), middle), n = points.length / 3;
  const tris = new Uint32Array(bytes(v.tris)), triFace = new Uint32Array(bytes(v.tri_face));
  const own = new Map<number, number>(), from: number[] = [], pointFace: number[] = [], index = new Uint32Array(tris.length);
  tris.forEach((p, i) => {
    const face = triFace[Math.floor(i / 3)], key = face * n + p;
    let q = own.get(key);
    if (q === undefined) {
      own.set(key, (q = from.push(p) - 1));
      pointFace.push(face);
    }
    index[i] = q;
  });
  const position = new Float32Array(3 * from.length);
  from.forEach((p, i) => position.set(points.subarray(3 * p, 3 * p + 3), 3 * i));
  return { position, index, triFace, pointFace: new Uint32Array(pointFace), middle,
    half: [at.size[0] / 2, at.size[2] / 2, at.size[1] / 2], diagonal: Math.hypot(...at.size), of: v.id };
}

/** A direction of the file on the stage */
export const turned = ([x, y, z]: number[]): Vector3 => new Vector3(x, z, -y);

export interface Spot { at: Vector3; normal: Vector3 }

/** Up to `n` places on a face, far from each other; the first is the nearest to its middle. */
export function spots(s: PartShape, face: Face, n: number): Spot[] {
  const middle = turned(face.center.map((c, i) => c - s.middle[i])), all: Spot[] = [], tri = new Triangle();
  const point = (i: number) => new Vector3().fromArray(s.position, 3 * s.index[i]);
  let first: Spot | null = null, near = Infinity;
  s.triFace.forEach((f, i) => {
    if (f !== face.id) return;
    tri.set(point(3 * i), point(3 * i + 1), point(3 * i + 2));
    const normal = tri.getNormal(new Vector3()), at = tri.closestPointToPoint(middle, new Vector3()), d = at.distanceTo(middle);
    if (d < near) { near = d; first = { at, normal }; }
    all.push({ at: tri.getMidpoint(new Vector3()), normal });
  });
  if (!first) return [];
  const out: Spot[] = [first], away = all.map((q) => q.at.distanceTo(out[0].at));
  while (out.length < n) {
    const k = away.reduce((best, d, i) => (d > away[best] ? i : best), 0);
    if (!(away[k] > 0.02 * s.diagonal)) break;
    out.push(all[k]);
    all.forEach((q, i) => { away[i] = Math.min(away[i], q.at.distanceTo(all[k].at)); });
  }
  return out;
}

export interface Arrow { tip: Vector3; dir: Vector3; long: number }

const AXIS: Record<Exclude<Dir, 'n' | 'v'>, number[]> = { X: [1, 0, 0], Y: [0, 1, 0], Z: [0, 0, 1] };

/** The arrows of a load, the first with its label at the tail. A pressure pushes everywhere, so it gets several. */
export function arrows(s: PartShape, face: Face, load: Pick<Load, 'unit' | 'dir' | 'sign' | 'way'>): Arrow[] {
  const long = 0.19 * s.diagonal;
  const at = (q: Spot, dir: Vector3, l: number): Arrow => ({
    dir, long: l, tip: dir.dot(q.normal) > 1e-6 ? q.at.clone().addScaledVector(dir, l) : q.at.clone(), // one that pulls starts at the face
  });
  if (load.unit === 'MPa') {
    return spots(s, face, 5).map((q) => at(q, q.normal.clone().multiplyScalar(-load.sign), 0.7 * long));
  }
  const [first] = spots(s, face, 1);
  if (!first) return [];
  const dir = (load.dir === 'n' ? turned(face.normal ?? [0, 0, 1]).negate() : turned(load.dir === 'v' ? load.way! : AXIS[load.dir])).multiplyScalar(load.sign).normalize();
  if (face.normal) return [at(first, dir, long)];
  // a hole or a shaft: the arrow ends where it reaches the face, on the line through its middle
  const middle = turned(face.center.map((c, i) => c - s.middle[i]));
  let back = 0;
  s.pointFace.forEach((f, i) => { if (f === face.id) back = Math.min(back, new Vector3().fromArray(s.position, 3 * i).sub(middle).dot(dir)); });
  return [{ dir, long, tip: middle.addScaledVector(dir, back) }];
}

/** The weight hangs below the part: the arrow starts where the part ends. */
export function weightArrow(s: PartShape, w: Weight): Arrow {
  const long = 0.19 * s.diagonal, dir = turned(AXIS[w.dir]).multiplyScalar(w.sign).normalize();
  const end = Math.abs(dir.x) * s.half[0] + Math.abs(dir.y) * s.half[1] + Math.abs(dir.z) * s.half[2];
  return { dir, long, tip: dir.clone().multiplyScalar(end + long) };
}

const WARP = 0.05, MOST = 0.25; // the largest move on screen as a share of the diagonal: usual, and at its real size at most

export interface PartScene extends Scene3D {
  /** only these parts are coloured */
  only?: number[];
  /** per kind: where its largest value is, and that value */
  peak: Record<string, { point: number; value: number }>;
}

/** A decoded result, turned and moved as the part is; its displacement is enlarged so that it can be seen. */
export function onStage(scene: Scene3D, s: PartShape): PartScene {
  const frames = scene.frames.map((f) => ({ ...f, u: upright(f.u.slice()) })), points = upright(scene.points.slice(), s.middle);
  const frame = frames.filter((f) => f.i <= 100).at(-1) ?? frames[0], { u } = frame; // the whole load; later ones let it go
  let top = 0;
  for (let i = 0; i < u.length; i += 3) top = Math.max(top, Math.hypot(u[i], u[i + 1], u[i + 2]));
  const share = top / s.diagonal;
  const exaggeration = !(share > 0) ? 1 : share < WARP ? WARP / share : share > MOST ? MOST / share : 1;
  const peak = Object.fromEntries(scene.kinds.map((k) => {
    const v = frame.values[k], point = v.reduce((best, x, i) => (x > v[best] ? i : best), 0);
    return [k, { point, value: v[point] }];
  }));
  return { ...scene, points, frames, exaggeration, peak };
}

/** Only the parts `ids` of an assembly, with colours of their own; null: all of them, the label where the part `lead` is stressed most. */
export function onlyOf(scene: PartScene, ids: number[] | null, lead: number): PartScene {
  const group = scene.group!, mine = ids ?? [lead], v = scene.frames.at(-1)!.values;
  const peak = Object.fromEntries(scene.kinds.map((k) => {
    let point = -1;
    v[k].forEach((x, i) => { if (mine.includes(group[i]) && (point < 0 || x > v[k][point])) point = i; });
    return [k, { point, value: v[k][point] ?? 0 }];
  }));
  if (!ids) return { ...scene, peak: { ...peak, deform: scene.peak.deform } };
  const tris: number[] = [];
  for (let i = 0; i < scene.tris.length; i += 3) if (ids.includes(group[scene.tris[i]])) tris.push(scene.tris[i], scene.tris[i + 1], scene.tris[i + 2]);
  return { ...scene, tris: new Uint32Array(tris), peak, max: Object.fromEntries(scene.kinds.map((k) => [k, peak[k].value])), only: ids };
}
