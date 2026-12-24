/** A direction that is turned by hand, by a button or by the keyboard: Canlı dene and Kırık dedektifi. */
import type { Vector3 } from 'three';
import type { Face, Load } from './api';
import { unit, type Way } from './live';
import { spots, turned, type PartShape } from './shape';

export const AXES: Record<string, Way> = { X: [1, 0, 0], Y: [0, 1, 0], Z: [0, 0, 1] };
export const dot = (a: Way, b: Way) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
/** closer than 0.003° */
export const same = (a: Way, b: Way) => dot(a, b) > 1 - 1e-9;

/** the direction a load was entered with */
export const wayOf = (load: Load, face: Face): Way => unit((load.dir === 'v' ? load.way! : load.dir === 'n' ? face.normal!.map((c) => -c) : AXES[load.dir]).map((c) => c * load.sign));
/** the middle of a face, on the stage */
export const middleOf = (shape: PartShape, face: Face): Vector3 => (face.normal && spots(shape, face, 1)[0]?.at) || turned(face.center.map((c, k) => c - shape.middle[k]));

export abstract class Aimed {
  dir = $state.raw<Way>([0, 0, -1]);
  #frame = 0;
  /** where the load is turning to */
  #to: Way | null = null;
  /** `still`: it is not on its way somewhere */
  abstract draw(still?: boolean): void;

  /** wherever it was turning to, it does not go on */
  halt(): void { cancelAnimationFrame(this.#frame); this.#to = null; }
  aim(dir: number[]): void {
    this.halt();
    this.dir = unit(dir);
    this.draw();
  }
  /** Turns there slowly, so that the colours are seen to flow. `either`: the other way round is as good */
  turn(to: Way, either = false): void {
    const from = this.dir;
    if (either && dot(from, to) < 0) to = [-to[0], -to[1], -to[2]];
    const far = Math.acos(Math.min(1, Math.max(-1, dot(from, to)))), start = performance.now(), long = 220 + 90 * far;
    if (far < 1e-3 || matchMedia('(prefers-reduced-motion: reduce)').matches) { Aimed.prototype.aim.call(this, to); return; }
    // the part of `to` that is square to `from`; straight back goes over any side
    let side = to.map((c, i) => c - from[i] * dot(from, to));
    if (Math.hypot(...side) < 1e-3) { const flat = Math.abs(from[2]) < 0.9 ? AXES.Z : AXES.X; side = flat.map((c, i) => c - from[i] * dot(from, flat)); }
    const over = unit(side);
    cancelAnimationFrame(this.#frame);
    this.#to = to;
    const go = (now: number) => {
      const q = Math.min(1, Math.max(0, (now - start) / long)), a = far * (q < 0.5 ? 2 * q * q : 1 - 2 * (1 - q) ** 2);
      this.dir = q === 1 ? to : unit(from.map((c, i) => c * Math.cos(a) + over[i] * Math.sin(a)));
      this.draw(q === 1);
      if (q < 1) this.#frame = requestAnimationFrame(go); else this.#to = null;
    };
    this.#frame = requestAnimationFrame(go);
  }
  /** Shift and the arrow keys, 1 = one press: round the upright axis, or up and down */
  nudge(round: number, up: number): void {
    const step = Math.PI / 36, a = Math.atan2(this.dir[1], this.dir[0]) + round * step, h = Math.min(Math.PI / 2 - 1e-4, Math.max(1e-4 - Math.PI / 2, Math.asin(Math.min(1, Math.max(-1, this.dir[2]))) + up * step));
    this.aim([Math.cos(h) * Math.cos(a), Math.cos(h) * Math.sin(a), Math.sin(h)]);
  }
  /** Nothing moves while the screen is left: a turn is at its end. */
  rest(): void { if (this.#to) Aimed.prototype.aim.call(this, this.#to); }
}
