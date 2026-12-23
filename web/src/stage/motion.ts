/** Everything that moves: springs, where each specimen stands, floating, turning and the colours spreading.
 *  Units are the scene's (a specimen is about 4.2 high), seconds and radians. No three.js here. */
export type Mode = 'pick' | 'sizes' | 'result';
export interface Spring { x: number; v: number }

export interface Motion {
  x: Spring; y: Spring; z: Spring; scale: Spring;
  /** sideways lean, fore and aft tilt, turn about the long axis */
  swing: Spring; tilt: Spring; yaw: Spring;
  /** how much it floats, 0..1 */
  float: Spring;
  /** how far the colours have spread from the middle; FULL = everywhere */
  reveal: number;
  /** lean and turn while another specimen is the chosen one */
  restSwing: number; restYaw: number;
}

export interface Scenario {
  mode: Mode;
  /** index of the chosen specimen and of the one facing the viewer (hovered while picking) */
  active: number; facing: number;
  /** visible width of the scene; narrow: the panel is under the stage, not beside it */
  width: number; narrow: boolean;
  /** prefers-reduced-motion */
  calm: boolean;
  /** the user turned the chosen specimen; held: the pointer is still down */
  turned: boolean; held: boolean;
  /** visible height in pixels */
  height: number;
  /** the chosen specimen carries a result */
  coloured: boolean;
}

export const TILT = 0.45; // furthest tilt by dragging
const FULL = 1.2;
const BANDS = 190; // pixels above and under the chosen specimen that are not its own
const LIFT = 77; // the free place is 12 pixels above the middle: 12 × the 6.43 units seen over the height
const LEAN = [-0.1, 0.075, -0.06];

export const clamp = (x: number, a: number, b: number) => Math.min(b, Math.max(a, x));

export function newMotion(i: number, restYaw: number): Motion {
  const at = (x: number): Spring => ({ x, v: 0 });
  return { x: at(0), y: at(0), z: at(0), scale: at(1), swing: at(0), tilt: at(0), yaw: at(restYaw),
    float: at(0), reveal: 0, restSwing: LEAN[i % LEAN.length], restYaw };
}

/** One step of a damped spring; returns its acceleration. */
export function spring(s: Spring, to: number, stiffness: number, damping: number, h: number, calm: boolean): number {
  if (calm) { s.x = to; s.v = 0; return 0; }
  const a = (to - s.x) * stiffness - s.v * damping;
  s.v += a * h;
  s.x += s.v * h;
  return a;
}

/** Moves every specimen `h` seconds (at most about 0.01) towards where the scenario wants it. */
export function step(all: Motion[], s: Scenario, h: number): void {
  const { calm, narrow, width } = s;
  const detail = s.mode !== 'pick';
  const gap = narrow ? width * 0.31 : Math.min(width * 0.27, 2.7);
  const side = narrow ? 0 : -width * 0.2; // the panel takes the right side
  const size = narrow ? 0.62 : 0.78;
  const whole = Math.min(1.08, 1.28 * (1 - BANDS / s.height)); // it stands whole between the bar and what is under it
  all.forEach((m, i) => {
    const front = detail && i === s.active, facing = front || (!detail && i === s.facing);
    const o = i - (all.length - 1) / 2;
    const away = side + Math.sign(i - s.active) * (width * 0.75 + 2); // the others leave the screen on their own side
    const pushed = spring(m.x, front ? side : detail ? away : o * gap, 75, 14.5, h, calm);
    spring(m.y, front ? (narrow ? 1.32 : LIFT / s.height) : narrow ? 0.6 : 0.48, 75, 15, h, calm);
    spring(m.z, front ? 0.3 : detail ? -0.6 : facing ? 0.35 : 0, 75, 15, h, calm);
    spring(m.scale, front ? (narrow ? 0.43 : whole) : facing ? size * 1.12 : size, 110, 17, h, calm);
    const still = s.mode === 'result';
    spring(m.float, still || calm ? 0 : front ? 0.6 : 1, 20, 9, h, calm);
    if (calm) { m.swing.x = 0; m.swing.v = 0; } else {
      const to = facing ? 0 : m.restSwing;
      m.swing.v += (-16 * (m.swing.x - to) - 3 * m.swing.v - clamp(pushed, -60, 60) * 0.05) * h;
      m.swing.x = clamp(m.swing.x + m.swing.v * h, -0.5, 0.5);
      if (still) m.swing.v *= 1 - 6 * h;
    }
    if (front && s.turned) {
      if (!s.held) {
        m.yaw.x += m.yaw.v * h; // coasts to a stop where the user left it
        m.yaw.v *= Math.exp(-2.2 * h);
        spring(m.tilt, 0, 30, 7, h, calm);
      }
    } else {
      spring(m.yaw, front ? -0.38 : facing ? 0 : m.restYaw, 60, 11, h, calm);
      spring(m.tilt, 0, 40, 9, h, calm);
    }
    revealing(m, front && s.coloured, h, calm);
  });
}

/** The colours spread from the middle outward in under a second and leave quicker. */
export function revealing(m: Motion, on: boolean, h: number, calm: boolean): void {
  if (calm) m.reveal = on ? FULL : 0;
  else m.reveal = on ? Math.min(FULL, m.reveal + 1.4 * h) : Math.max(0, m.reveal - 4.3 * h);
}

/** The slow drift of a floating specimen at time `t`, on top of its springs. */
export function sway(m: Motion, t: number, i: number, calm: boolean): { bob: number; tilt: number; lean: number; yaw: number } {
  if (calm) return { bob: 0, tilt: 0, lean: 0, yaw: 0 };
  const f = m.float.x, p = t + i * 2.1;
  return { bob: f * 0.075 * Math.sin(p * 1.05), tilt: f * 0.05 * Math.sin(p * 0.8 + 1),
    lean: f * 0.028 * Math.sin(p * 0.65), yaw: f * 0.13 * Math.sin(p * 0.5) };
}

/** A push that makes the row swing when the choice moves from one specimen to another. */
export function kick(all: Motion[], i: number, direction: number): void {
  all.forEach((m, j) => { const n = Math.abs(i - j); m.swing.v += direction * (n ? 0.55 / n : 1.5); });
}
