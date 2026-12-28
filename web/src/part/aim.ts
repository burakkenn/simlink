/** The arrow of a load that is turned by hand, the ball at its tail, and the dots of all directions around it. */
import * as THREE from 'three';
import { BANDS } from '../stage/shading';
import type { Dot } from './live';
import { turned } from './shape';

export class AimArrow {
  readonly group = new THREE.Group();
  /** from the loaded face to the ball */
  readonly reach: number;
  private balls: [THREE.Mesh, number][] = [];
  /** of these directions */
  private of: Dot[] = [];
  private press = 1;
  private seen = false;
  private globe: THREE.Points | null = null;
  private mine: { dispose(): void }[] = [];
  private arrow = new THREE.Group();

  constructor(private diagonal: number, colour: string) {
    const d = diagonal, thin = 0.0105 * d, tip = 0.05 * d, head = 0.06 * d, R = this.reach = 0.29 * d;
    const solid = new THREE.MeshStandardMaterial({ color: colour, emissive: colour, emissiveIntensity: 0.45, roughness: 0.4 });
    const ghost = new THREE.MeshBasicMaterial({ color: colour, transparent: true, opacity: 0.3, depthTest: false, depthWrite: false }); // seen, faintly, through the part
    const white = new THREE.MeshBasicMaterial({ color: '#ffffff', side: THREE.BackSide });
    const rod = new THREE.CylinderGeometry(thin, thin, R - tip - head, 16), cone = new THREE.ConeGeometry(2.7 * thin, head, 24), round = new THREE.SphereGeometry(1, 32, 20);
    this.mine.push(solid, ghost, white, rod, cone, round);
    for (const m of [solid, ghost]) {
      const a = new THREE.Mesh(rod, m), b = new THREE.Mesh(cone, m);
      a.position.y = -(R + tip + head) / 2;
      b.position.y = -tip - head / 2;
      this.arrow.add(a, b);
    }
    for (const [m, size] of [[solid, 0.036], [white, 0.043]] as const) {
      const ball = new THREE.Mesh(round, m);
      ball.position.y = -R;
      this.balls.push([ball, size * d]);
      this.arrow.add(ball);
    }
    this.grow(1);
    this.group.add(this.arrow);
  }

  /** `at`: the loaded face, `dir`: the way it is pushed, both on the stage */
  place(at: THREE.Vector3, dir: THREE.Vector3): void {
    this.group.position.copy(at);
    this.arrow.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
  }
  /** the ball `times` as large: a finger has to see it */
  grow(times: number): void { for (const [ball, size] of this.balls) ball.scale.setScalar(size * times * this.press); }
  /** `ease`: how much of the way is gone in this frame. A held ball is a little larger; the dots come and go softly. */
  advance(held: boolean, ease: number): void {
    this.press += ((held ? 1.15 : 1) - this.press) * ease;
    if (!this.globe) return;
    const look = this.globe.material as THREE.PointsMaterial;
    look.opacity += ((this.seen ? 0.6 : 0) - look.opacity) * ease;
    this.globe.visible = look.opacity > 0.01;
  }
  /** where the ball stands for each of them */
  private static around(dots: Dot[], reach: number): THREE.BufferAttribute { return new THREE.BufferAttribute(new Float32Array(dots.flatMap((q) => turned(q.dir).multiplyScalar(-reach).toArray())), 3); }
  /** the ball with its rim, as a share of `reach` */
  static readonly BALL = 0.043 / 0.29;

  /** share × the value of a dot: 1 is the end of the colour scale; `own`: colours of its own instead */
  paint(dots: Dot[], share: number, seen: boolean, own?: (v: number) => string): void {
    if (this.globe && this.of !== dots) {
      const g = this.globe.geometry;
      g.setAttribute('position', AimArrow.around(dots, this.reach));
      if (g.getAttribute('color').count !== dots.length) g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(3 * dots.length), 3));
    }
    this.of = dots;
    if (!this.globe && dots.length) {
      const g = new THREE.BufferGeometry(), look = new THREE.PointsMaterial({ size: 0.042, vertexColors: true, transparent: true, opacity: 0, depthWrite: false });
      g.setAttribute('position', AimArrow.around(dots, this.reach));
      g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(3 * dots.length), 3));
      this.globe = new THREE.Points(g, look);
      this.mine.push(g, look);
      this.group.add(this.globe);
    }
    if (!this.globe) return;
    this.seen = seen;
    if (!seen) return;
    const c = this.globe.geometry.getAttribute('color') as THREE.BufferAttribute, tone = BANDS.map((b) => new THREE.Color(b)), mine = new Map<string, THREE.Color>();
    const ownTone = (v: number) => { const k = own!(v); if (!mine.has(k)) mine.set(k, new THREE.Color(k)); return mine.get(k)!; };
    dots.forEach((q, i) => { const t = own ? ownTone(q.peak) : tone[Math.min(tone.length - 1, Math.floor(tone.length * q.peak * share))]; c.setXYZ(i, t.r, t.g, t.b); });
    c.needsUpdate = true;
  }
  dispose(): void { this.mine.forEach((m) => m.dispose()); }
}
