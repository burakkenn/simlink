/** The plain shapes of the four templates, as simlink/templates/*.py model them, so that the ANSYS result
 *  takes the place of the plain shape without a jump. All mm, centred on 0, the pulled axis along y. */
import type { TemplateKey } from '../lib/api';

export type Params = Record<string, number>;
export type RoundKey = 'tensile' | 'notched';
export interface Profile { y: number[]; r: number[] }
/** A plate-like shape: closed rings in x-y with the material on their left (outline counter-clockwise, holes clockwise). */
export interface Planform { outline: [number, number][]; holes: [number, number][][]; thickness: number }

const ARC = 24; // points on a notch or fillet arc

/** Upper half of the outline as [y, half width]. `wide`, `grip`: full widths of the gauge and of the grip.
 *  Finite for every finite size: a box being typed in passes through 0. */
function half(p: Params, wide: number, grip: number, notch: boolean): [number, number][] {
  const ro = wide / 2, rg = grip / 2, rise = rg - ro;
  const R = Math.max(p.R, 0), r = Math.max(p.r, 1e-3); // r = 0: a slot too narrow to see
  const out: [number, number][] = [];
  let hc = p.Lc / 2;
  const depth = notch ? ro - p.d / 2 : 0;
  if (depth > 0) {
    const w = r <= depth ? r : Math.sqrt(r ** 2 - (r - depth) ** 2);
    const end = Math.asin(Math.min(1, w / r));
    for (let i = 0; i <= ARC; i++) {
      const a = (end * i) / ARC;
      out.push([r * Math.sin(a), p.d / 2 + r * (1 - Math.cos(a))]);
    }
    out.push([w, ro]); // U notch: the straight flank; otherwise the arc is already there
    hc = Math.max(hc, w);
  } else out.push([0, ro * (1 - (p.defect ?? 0))]); // tapered from the small middle defect to the full size
  out.push([hc, ro]);
  const end = rise <= 0 ? 0 : Math.acos(Math.max(0, 1 - rise / R));
  for (let i = 1; end > 0 && i <= ARC; i++) {
    const a = (end * i) / ARC;
    out.push([hc + R * Math.sin(a), ro + R * (1 - Math.cos(a))]);
  }
  out.push([out[out.length - 1][0], rg]); // a shoulder higher than R ends in a step
  out.push([hc + Math.max(R, rise) + grip, rg]);
  return rising(out);
}

/** Drops doubled points and gives a step a hair of height, so y always rises. */
function rising(points: [number, number][]): [number, number][] {
  const eps = 1e-6 * points[points.length - 1][0];
  const out: [number, number][] = [];
  for (const [y, r] of points) {
    const last = out[out.length - 1];
    if (last && y - last[0] < eps) {
      if (Math.abs(r - last[1]) > eps) out.push([last[0] + eps, r]);
    } else out.push([y, r]);
  }
  return out;
}

function whole(up: [number, number][]): Profile {
  const all = [...up.slice(1).reverse().map(([y, r]): [number, number] => [-y, r]), ...up];
  return { y: all.map((p) => p[0]), r: all.map((p) => p[1]) };
}

/** Radius over the whole length of a round specimen. */
export function profile(key: RoundKey, p: Params): Profile {
  return whole(half(p, p.D, p.Dg, key === 'notched'));
}

export function flatShape(p: Params): Planform {
  const { y, r } = whole(half(p, p.W, p.Wg, false));
  const right = y.map((v, i): [number, number] => [r[i], v]);
  return { outline: [...right, ...right.map(([x, v]): [number, number] => [-x, v]).reverse()], holes: [], thickness: p.t };
}

export function plateShape(p: Params): Planform {
  const x = p.W / 2, y = p.L / 2, n = 96;
  const hole = Array.from({ length: n }, (_, i): [number, number] => {
    const a = (-2 * Math.PI * i) / n;
    return [(p.d / 2) * Math.cos(a), (p.d / 2) * Math.sin(a)];
  });
  return { outline: [[-x, -y], [x, -y], [x, y], [-x, y]], holes: [hole], thickness: p.t };
}

export function bodyLength(key: TemplateKey, p: Params): number {
  if (key === 'plate') return p.L;
  const [wide, grip] = key === 'flat' ? [p.W, p.Wg] : [p.D, p.Dg];
  return 2 * half(p, wide, grip, key === 'notched').at(-1)![0];
}
