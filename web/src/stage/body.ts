/** Drawable bodies in mm. A body is built once; `pose` then moves its points and sets its colours by rewriting
 *  the same buffers, so scrubbing the load or switching the colour kind never rebuilds a geometry. */
import { BufferAttribute, BufferGeometry, ShapeUtils, Vector2 } from 'three';
import type { Planform, Profile } from './shapes';
import type { Scene3D } from './result';

export interface Body {
  geometry: BufferGeometry;
  /** `u`: displacement of every source point (null: unloaded); `v`: its value 0..1 (null: as it is) */
  pose(u: Float32Array | null, v: Float32Array | null): void;
  /** extent of the last pose */
  top: number; bottom: number; halfX: number; halfZ: number;
}

const FAR = 1e3;
const TURN = 72; // facets around a full turn
const SHARP = Math.cos((40 * Math.PI) / 180); // two faces meeting at more than 40° keep their edge
const OPEN = Math.PI / 4; // half the opening of the cut-away view
const MIDDLE = Math.PI / 2 - 0.24; // where it looks: at the viewer (+z), allowing for the turn a chosen specimen stands at

/** Allocates the buffers for vertices that each follow one source point and wires up `pose`.
 *  `place` writes positions and normals from the displaced source points; `axis` is a vertex's distance
 *  from the line where the two faces of a cut meet (FAR: not on such a face). */
function body(points: Float32Array, source: Uint32Array, index: Uint32Array,
  place: (q: Float32Array, P: Float32Array, N: Float32Array) => void, axis = new Float32Array(source.length).fill(FAR)): Body {
  const n = source.length, geometry = new BufferGeometry();
  const position = new BufferAttribute(new Float32Array(3 * n), 3), normal = new BufferAttribute(new Float32Array(3 * n), 3);
  const value = new BufferAttribute(new Float32Array(n), 1), along = new BufferAttribute(new Float32Array(n), 1);
  geometry.setAttribute('position', position).setAttribute('normal', normal);
  geometry.setAttribute('value', value).setAttribute('along', along);
  geometry.setAttribute('axis', new BufferAttribute(axis, 1));
  geometry.setIndex(new BufferAttribute(index, 1));
  let end = 0;
  for (let i = 1; i < points.length; i += 3) end = Math.max(end, Math.abs(points[i]));
  for (let i = 0; i < n; i++) along.array[i] = Math.abs(points[3 * source[i] + 1]) / end; // 0 middle … 1 ends
  const q = new Float32Array(points.length);
  const self: Body = {
    geometry, top: 0, bottom: 0, halfX: 0, halfZ: 0,
    pose(u, v) {
      for (let i = 0; i < q.length; i++) q[i] = points[i] + (u ? u[i] : 0);
      const P = position.array as Float32Array;
      place(q, P, normal.array as Float32Array);
      position.needsUpdate = normal.needsUpdate = true;
      if (v) {
        for (let i = 0; i < n; i++) value.array[i] = v[source[i]];
        value.needsUpdate = true;
      }
      self.top = -Infinity; self.bottom = Infinity; self.halfX = self.halfZ = 0;
      for (let i = 0; i < P.length; i += 3) {
        self.halfX = Math.max(self.halfX, Math.abs(P[i]));
        self.top = Math.max(self.top, P[i + 1]);
        self.bottom = Math.min(self.bottom, P[i + 1]);
        self.halfZ = Math.max(self.halfZ, Math.abs(P[i + 2]));
      }
    },
  };
  self.pose(null, null);
  return self;
}

/** The outline of a section as rows (a point with one smooth normal) and segments between two rows.
 *  At a sharp corner the point gets two rows. The material is on the left of every edge. */
function outline(points: Float32Array, edges: Uint32Array) {
  const n = edges.length / 2;
  const into = new Map<number, number>(), from = new Map<number, number>();
  for (let e = 0; e < n; e++) { from.set(edges[2 * e], e); into.set(edges[2 * e + 1], e); }
  const across = (q: Float32Array, e: number): [number, number] => { // outward, as long as the edge
    const a = 3 * edges[2 * e], b = 3 * edges[2 * e + 1];
    return [q[b + 1] - q[a + 1], q[a] - q[b]];
  };
  const smooth = (e: number, g: number | undefined) => {
    if (g === undefined) return false;
    const [a, b] = across(points, e), [c, d] = across(points, g);
    return a * c + b * d >= SHARP * Math.hypot(a, b) * Math.hypot(c, d);
  };
  const rows: { point: number; edges: number[] }[] = [], ends = new Uint32Array(2 * n), shared = new Map<number, number>();
  const row = (point: number, e: number, other: number | undefined) => {
    if (!smooth(e, other)) return rows.push({ point, edges: [e] }) - 1;
    let r = shared.get(point);
    if (r === undefined) shared.set(point, (r = rows.push({ point, edges: [e, other!] }) - 1));
    return r;
  };
  for (let e = 0; e < n; e++) {
    ends[2 * e] = row(edges[2 * e], e, into.get(edges[2 * e]));
    ends[2 * e + 1] = row(edges[2 * e + 1], e, from.get(edges[2 * e + 1]));
  }
  const normal = (q: Float32Array, r: number): [number, number] => {
    let x = 0, y = 0;
    for (const e of rows[r].edges) { const [a, b] = across(q, e); x += a; y += b; }
    const l = Math.hypot(x, y) || 1;
    return [x / l, y / l];
  };
  return { rows, ends, normal };
}

/** Two copies of a section's own triangles, the first facing +z (or along the turn), the second the other way. */
function faces(tris: Uint32Array, first: number, second: number, index: number[]): void {
  for (let i = 0; i < tris.length; i += 3) {
    const [a, b, c] = [tris[i], tris[i + 1], tris[i + 2]];
    index.push(first + a, first + b, first + c, second + a, second + c, second + b);
  }
}

/** A half section (x = radius) turned about y; `cut` leaves a quarter open and closes it with two section faces. */
export function spin(points: Float32Array, tris: Uint32Array, edges: Uint32Array, cut: boolean): Body {
  const { rows, ends, normal } = outline(points, edges);
  const seg = cut ? (TURN * 3) / 4 : TURN, start = cut ? MIDDLE + OPEN : 0;
  const sweep = cut ? 2 * Math.PI - 2 * OPEN : 2 * Math.PI, w = seg + 1, n = points.length / 3;
  const cos = Array.from({ length: w }, (_, j) => Math.cos(start + (sweep * j) / seg));
  const sin = Array.from({ length: w }, (_, j) => Math.sin(start + (sweep * j) / seg));
  const skinned = rows.length * w, source = new Uint32Array(skinned + (cut ? 2 * n : 0)), index: number[] = [];
  const axis = new Float32Array(source.length).fill(FAR);
  rows.forEach((r, i) => source.fill(r.point, i * w, (i + 1) * w));
  for (let e = 0; e < ends.length; e += 2) {
    for (let j = 0; j < seg; j++) {
      const a = ends[e] * w + j, b = ends[e + 1] * w + j;
      index.push(a, b, a + 1, b, b + 1, a + 1);
    }
  }
  if (cut) {
    for (let i = 0; i < n; i++) {
      source[skinned + i] = source[skinned + n + i] = i;
      axis[skinned + i] = axis[skinned + n + i] = points[3 * i];
    }
    faces(tris, skinned, skinned + n, index); // the turn ends at the first face and starts at the second
  }
  return body(points, source, new Uint32Array(index), (q, P, N) => {
    let o = 0;
    const put = (r: number, y: number, c: number, s: number, nx: number, ny: number, nz: number) => {
      P[o] = r * c; P[o + 1] = y; P[o + 2] = r * s;
      N[o] = nx; N[o + 1] = ny; N[o + 2] = nz;
      o += 3;
    };
    rows.forEach(({ point }, i) => {
      const [nr, ny] = normal(q, i), r = q[3 * point], y = q[3 * point + 1];
      for (let j = 0; j < w; j++) put(r, y, cos[j], sin[j], nr * cos[j], ny, nr * sin[j]);
    });
    if (!cut) return;
    for (const [j, way] of [[seg, 1], [0, -1]]) {
      for (let i = 0; i < n; i++) put(q[3 * i], q[3 * i + 1], cos[j], sin[j], -sin[j] * way, 0, cos[j] * way);
    }
  }, axis);
}

/** A whole section in x-y given a thickness along z. */
export function extrude(points: Float32Array, tris: Uint32Array, edges: Uint32Array, thickness: number): Body {
  const { rows, ends, normal } = outline(points, edges);
  const n = points.length / 3, z = thickness / 2, source = new Uint32Array(2 * n + 2 * rows.length), index: number[] = [];
  for (let i = 0; i < n; i++) source[i] = source[n + i] = i;
  rows.forEach((r, i) => { source[2 * n + 2 * i] = source[2 * n + 2 * i + 1] = r.point; });
  faces(tris, 0, n, index);
  for (let e = 0; e < ends.length; e += 2) {
    const a = 2 * n + 2 * ends[e], b = 2 * n + 2 * ends[e + 1]; // even: back, odd: front
    index.push(a, b, a + 1, b, b + 1, a + 1);
  }
  return body(points, source, new Uint32Array(index), (q, P, N) => {
    for (let i = 0; i < source.length; i++) {
      const o = 3 * i, side = i >= 2 * n, front = side ? (i - 2 * n) % 2 === 1 : i < n;
      P[o] = q[3 * source[i]]; P[o + 1] = q[3 * source[i] + 1]; P[o + 2] = front ? z : -z;
      const [x, y] = side ? normal(q, (i - 2 * n) >> 1) : [0, 0];
      N[o] = x; N[o + 1] = y; N[o + 2] = side ? 0 : front ? 1 : -1;
    }
  });
}

/** A finished outer surface; its edges stay sharp, its curved sides smooth. */
export function skin(points: Float32Array, tris: Uint32Array): Body {
  const n = points.length / 3, index = new Uint32Array(tris.length);
  // every point starts a list of vertices, one per smooth group of the faces around it
  const head = new Int32Array(n).fill(-1), next: number[] = [], source: number[] = [], lead: number[] = [];
  const f = new Float32Array(3);
  const cross = (q: Float32Array, t: number) => {
    const a = 3 * tris[t], b = 3 * tris[t + 1], c = 3 * tris[t + 2];
    const ex = q[b] - q[a], ey = q[b + 1] - q[a + 1], ez = q[b + 2] - q[a + 2];
    const gx = q[c] - q[a], gy = q[c + 1] - q[a + 1], gz = q[c + 2] - q[a + 2];
    f[0] = ey * gz - ez * gy; f[1] = ez * gx - ex * gz; f[2] = ex * gy - ey * gx;
    return Math.hypot(f[0], f[1], f[2]) || 1;
  };
  for (let t = 0; t < tris.length; t += 3) {
    const l = cross(points, t);
    for (let k = 0; k < 3; k++) {
      const p = tris[t + k];
      let v = head[p];
      while (v >= 0 && (lead[3 * v] * f[0] + lead[3 * v + 1] * f[1] + lead[3 * v + 2] * f[2]) / l < SHARP) v = next[v];
      if (v < 0) {
        v = source.push(p) - 1;
        next.push(head[p]);
        head[p] = v;
        lead.push(f[0] / l, f[1] / l, f[2] / l);
      }
      index[t + k] = v;
    }
  }
  const from = new Uint32Array(source);
  return body(points, from, index, (q, P, N) => {
    for (let i = 0; i < from.length; i++) for (let k = 0; k < 3; k++) P[3 * i + k] = q[3 * from[i] + k];
    N.fill(0);
    for (let t = 0; t < tris.length; t += 3) {
      cross(q, t);
      for (let k = 0; k < 3; k++) {
        const o = 3 * index[t + k];
        N[o] += f[0]; N[o + 1] += f[1]; N[o + 2] += f[2];
      }
    }
    for (let o = 0; o < N.length; o += 3) {
      const l = Math.hypot(N[o], N[o + 1], N[o + 2]) || 1;
      N[o] /= l; N[o + 1] /= l; N[o + 2] /= l;
    }
  });
}

/** Plain round specimen. */
export function turned({ y, r }: Profile): Body {
  const last = y.length - 1, points: number[] = [0, y[0], 0];
  y.forEach((v, i) => points.push(r[i], v, 0));
  points.push(0, y[last], 0);
  const edges = Array.from({ length: y.length + 1 }, (_, i) => [i, i + 1]).flat();
  return spin(new Float32Array(points), new Uint32Array(), new Uint32Array(edges), false);
}

/** Plain plate-like specimen. */
export function planform({ outline: outer, holes, thickness }: Planform): Body {
  const rings = [outer, ...holes], edges: number[] = [];
  let start = 0;
  for (const ring of rings) {
    ring.forEach((_, i) => edges.push(start + i, start + ((i + 1) % ring.length)));
    start += ring.length;
  }
  const flat = rings.flat(), vectors = rings.map((ring) => ring.map(([x, y]) => new Vector2(x, y)));
  const tris = ShapeUtils.triangulateShape(vectors[0], vectors.slice(1)).flatMap(([a, b, c]) => {
    const [p, q, s] = [flat[a], flat[b], flat[c]];
    return (q[0] - p[0]) * (s[1] - p[1]) - (q[1] - p[1]) * (s[0] - p[0]) > 0 ? [a, b, c] : [a, c, b];
  });
  return extrude(new Float32Array(flat.flatMap(([x, y]) => [x, y, 0])), new Uint32Array(tris), new Uint32Array(edges), thickness);
}

/** The body an ANSYS result is drawn on. */
export function resultBody(s: Scene3D, cut: boolean): Body {
  if (s.shape === 'solid') return skin(s.points, s.tris);
  if (s.shape === 'plane') return extrude(s.points, s.tris, s.edges, s.thickness ?? 1);
  return spin(s.points, s.tris, s.edges, cut);
}
