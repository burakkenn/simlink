/** One specimen on the stage: its body, its shadow and where they stand. stage.ts decides what it should do. */
import * as THREE from 'three';
import type { TemplateKey } from '../lib/api';
import { planform, turned, type Body } from './body';
import { clamp, newMotion, sway, type Motion } from './motion';
import { metal, shadowTexture, type Metal } from './shading';
import { bodyLength, flatShape, plateShape, profile, type Params } from './shapes';

const HEIGHT = 4.2; // scene units, of a specimen at the sizes it came with
const WIDEST = 4; // a very wide one gets smaller, so it stays beside the panel

/** where a specimen stands, in CSS pixels from the canvas's top left corner, without its floating */
export interface Place { key: TemplateKey; x: number; y: number; width: number; height: number }

/** What all specimens share. */
export class Common {
  readonly scene = new THREE.Scene();
  /** background colour, sRGB 0..1 */
  readonly ground = { value: new THREE.Vector3() };
  readonly shadowColor = new THREE.Color();
  readonly shadowMap = shadowTexture();
  readonly shadowPlane = new THREE.PlaneGeometry(1, 1);
  dispose(): void {
    this.shadowMap.dispose();
    this.shadowPlane.dispose();
  }
}

export class Specimen {
  readonly motion: Motion;
  /** the plain shape of `params` */
  plain: Body;
  /** the body on screen: `plain` or a result's */
  body: Body;
  private k: number; // scene units per mm
  private readonly k0: number; // the same at the sizes it came with
  private root = new THREE.Group();
  private lean = new THREE.Group();
  private mesh: THREE.Mesh<THREE.BufferGeometry, Metal>;
  readonly shadow: THREE.Mesh<THREE.PlaneGeometry, THREE.MeshBasicMaterial>;

  /** `before`: the specimen whose place it takes over, movement included */
  constructor(private common: Common, readonly key: TemplateKey, private params: Params, private i: number, before?: Specimen) {
    // a flat shape waits turned aside and shows its face when it is chosen
    const restYaw = key === 'plate' ? Math.PI / 2 - 0.12 : key === 'flat' ? 0.95 : 0;
    this.motion = before ? { ...before.motion, restYaw, reveal: 0 } : newMotion(i, restYaw);
    this.params = { ...params };
    // there is no last shape to keep yet: a size that is no number counts as 0 until a real one comes
    params = Object.fromEntries(Object.entries(params).map(([name, v]) => [name, Number.isFinite(v) ? v : 0]));
    const length = bodyLength(key, params);
    this.k0 = length > 0 ? HEIGHT / length : 1;
    this.plain = this.body = plainBody(key, params);
    this.k = fit(this.k0, this.plain);
    this.mesh = new THREE.Mesh(this.plain.geometry, metal(common.ground));
    this.mesh.frustumCulled = false; // its points move without a new bounding sphere
    this.shadow = new THREE.Mesh(common.shadowPlane, new THREE.MeshBasicMaterial({
      map: common.shadowMap, color: common.shadowColor, transparent: true, depthWrite: false }));
    this.root.add(this.lean.add(this.mesh));
    common.scene.add(this.root, this.shadow);
  }

  /** Builds the plain shape anew; false when nothing changed or a size is no number (the last shape stays).
   *  The scale stays, so a longer specimen looks longer, unless it would no longer fit. */
  setParams(params: Params): boolean {
    const keys = Object.keys(params);
    if (keys.length === Object.keys(this.params).length && keys.every((n) => params[n] === this.params[n])) return false;
    const length = bodyLength(this.key, params), next = plainBody(this.key, params), old = this.plain;
    if (![length, next.top, next.bottom, next.halfX, next.halfZ].every(Number.isFinite)) {
      next.geometry.dispose();
      return false;
    }
    this.params = { ...params };
    // from k0 each time, so sizes typed on the way leave no trace
    if (length > 0) this.k = fit(clamp(this.k0, (0.7 * HEIGHT) / length, (1.1 * HEIGHT) / length), next);
    this.plain = next;
    if (this.body === old) this.show(this.plain);
    old.geometry.dispose();
    return true;
  }

  show(body: Body): void {
    this.body = body;
    this.mesh.geometry = body.geometry;
  }

  /** Moves the drawn objects to where the motion has got to at time `t`. */
  place(t: number, calm: boolean, narrow: boolean): void {
    const m = this.motion, b = this.body, w = sway(m, t, this.i, calm), size = this.k * m.scale.x, yaw = m.yaw.x + w.yaw;
    this.root.position.set(m.x.x, m.y.x + w.bob, m.z.x);
    this.lean.rotation.set(m.tilt.x + w.tilt, 0, m.swing.x + w.lean);
    this.mesh.rotation.y = yaw;
    this.mesh.scale.setScalar(size);
    this.mesh.material.userData.uFade.value = m.fade.x;
    this.mesh.material.userData.uReveal.value = m.reveal;
    const flat = this.key === 'plate' || this.key === 'flat';
    const wide = flat ? 2 * (Math.abs(Math.cos(yaw)) * b.halfX + Math.abs(Math.sin(yaw)) * b.halfZ) * size + 0.12 : 2 * b.halfX * size;
    this.shadow.position.set(m.x.x, m.y.x + b.bottom * size - (narrow ? 0.16 : 0.24), m.z.x - 0.1);
    this.shadow.scale.set(wide * 2.1 * (1 + w.bob * 1.5), 0.2, 1);
    this.shadow.material.opacity = (0.34 - w.bob * 1.4) * (1 - m.fade.x);
  }

  /** `eye`: the camera; `focal`: pixels a unit covers one unit away from it; `width`, `height`: the canvas. */
  screen(eye: THREE.Vector3, focal: number, width: number, height: number): Place {
    const m = this.motion, b = this.body, px = focal / (eye.z - m.z.x), size = this.k * m.scale.x * px;
    const wide = 2 * Math.max(b.halfX, b.halfZ) * size;
    return { key: this.key, width: Math.round(wide), height: Math.round((b.top - b.bottom) * size),
      x: Math.round(width / 2 + (m.x.x - eye.x) * px - wide / 2),
      y: Math.round(height / 2 - (m.y.x - eye.y) * px - b.top * size) };
  }

  dispose(): void {
    this.common.scene.remove(this.root, this.shadow);
    this.plain.geometry.dispose();
    this.mesh.material.dispose();
    this.shadow.material.dispose();
  }
}

const fit = (k: number, b: Body): number => {
  const wide = 2 * Math.max(b.halfX, b.halfZ);
  return wide * k > WIDEST ? WIDEST / wide : k;
};

function plainBody(key: TemplateKey, p: Params): Body {
  return key === 'plate' ? planform(plateShape(p)) : key === 'flat' ? planform(flatShape(p)) : turned(profile(key, p));
}
