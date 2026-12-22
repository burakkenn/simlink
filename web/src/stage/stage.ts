/** The stage: specimens floating in front of the page's background, one of them carrying an ANSYS result.
 *
 *  - The canvas fills the page; under 1000 px width the chosen specimen stands above the panel, else left of it.
 *  - Colours come only from `setResult`. The result belongs to the specimen chosen at that moment and shows in
 *    mode 'result'; choosing another specimen drops it. `setParams` never touches it: call `setResult(null)`.
 *  - The theme is followed by itself: `--bg` and `--ink` are read again when <html> changes its attributes or the
 *    system's colour scheme does. So is "reduce motion".
 *  - Without WebGL `ok` is false and every method is still safe to call. */
import * as THREE from 'three';
import type { TemplateKey } from '../lib/api';
import { resultBody, type Body } from './body';
import { dragOn } from './drag';
import { TILT, clamp, kick, spring, step, type Mode, type Scenario } from './motion';
import { poseAt, type Scene3D } from './result';
import { light, readTheme } from './shading';
import type { Params } from './shapes';
import { Common, Specimen, type Place } from './specimen';

export type { Mode } from './motion';
export type { Place } from './specimen';
export interface StageSpecimen { key: TemplateKey; params: Params }

const EYE = 12, HALF_VIEW = Math.PI / 12; // camera distance and half its opening
const NARROW = 1000;
const MAX_ZOOM = 3;

interface Shown { slot: Specimen; scene: Scene3D; cut: boolean; body: Body; u: Float32Array; v: Float32Array }

export class Stage {
  private renderer: THREE.WebGLRenderer | null = null;
  private common = new Common();
  private camera = new THREE.PerspectiveCamera((2 * HALF_VIEW * 180) / Math.PI, 1, 0.1, 60);
  private slots: Specimen[] = [];
  private active: TemplateKey | null = null;
  private hovered: TemplateKey | null = null;
  private mode: Mode = 'pick';
  private result: { key: TemplateKey; scene: Scene3D; kind: string } | null = null;
  private shown: Shown | null = null;
  private stale = false; // the shown result must be posed again before the next frame
  private load = Infinity;
  private cut = false;
  private turnedByHand = false;
  private held = false;
  private zoomTo = 1;
  private zoomNow = { x: 1, v: 0 };
  private width = 1;
  private height = 1;
  private clock = 0;
  private last = 0;
  private request = 0;
  private layout = '';
  private layoutCbs = new Set<(places: Place[]) => void>();
  private zoomCbs = new Set<(z: number) => void>();
  private lostCbs = new Set<() => void>();
  private cleanup: (() => void)[] = [];
  private reduce = matchMedia('(prefers-reduced-motion: reduce)');

  constructor(private canvas: HTMLCanvasElement) {
    const gl = canvas.getContext('webgl2', { alpha: true, antialias: true, premultipliedAlpha: true });
    if (!gl) return;
    try {
      this.renderer = new THREE.WebGLRenderer({ canvas, context: gl, antialias: true, alpha: true });
      const room = light(this.common.scene, this.renderer);
      this.cleanup.push(() => room.dispose());
    } catch {
      this.renderer?.dispose();
      this.renderer = null;
      return;
    }
    const on = (target: EventTarget, type: string, fn: () => void) => {
      target.addEventListener(type, fn);
      this.cleanup.push(() => target.removeEventListener(type, fn));
    };
    const theme = () => {
      readTheme(document.documentElement, this.common.ground.value, this.common.shadowColor);
      for (const s of this.slots) s.shadow.material.color.copy(this.common.shadowColor);
    };
    theme();
    const themed = new MutationObserver(theme);
    themed.observe(document.documentElement, { attributes: true });
    on(matchMedia('(prefers-color-scheme: dark)'), 'change', theme);
    const sized = new ResizeObserver(() => { this.resize(); this.run(); }); // also when it is hidden or shown again
    sized.observe(canvas);
    this.cleanup.push(() => { themed.disconnect(); sized.disconnect(); });
    on(document, 'visibilitychange', () => this.run());
    on(canvas, 'webglcontextlost', () => this.lose());
    this.resize();
    this.run();
  }

  /** false: no WebGL, or it was lost; show the pictures instead (`onLost` tells when) */
  get ok(): boolean { return this.renderer !== null; }

  /** the zoom it is heading for, 1..3 */
  get zoom(): number { return this.zoomTo; }

  /** true while the displacement on screen is enlarged (the plate's result): say so next to it */
  get exaggerated(): boolean { return this.wanted() !== null && this.result!.scene.exaggeration !== 1; }

  /** The specimens from left to right. One that keeps its place and key only gets new sizes;
   *  another key in the same place (Yuvarlak / Yassı) takes over its movement. */
  setSpecimens(list: StageSpecimen[]): void {
    this.slots.splice(list.length).forEach((s) => this.remove(s));
    list.forEach(({ key, params }, i) => {
      const old = this.slots[i];
      if (old?.key === key) return this.setParams(key, params);
      const slot = new Specimen(this.common, key, params, i, old);
      if (old) {
        if (!this.reduce.matches) slot.motion.swing.v += 0.8;
        this.remove(old);
      }
      this.slots[i] = slot;
    });
    this.sync();
  }

  select(key: TemplateKey, mode: Mode): void {
    if (key === this.active && mode === this.mode) return;
    const from = this.index(this.active), to = this.index(key);
    if (key !== this.active || mode === 'pick') {
      if (mode === 'pick' && from >= 0 && to >= 0 && !this.reduce.matches) {
        kick(this.slots.map((s) => s.motion), to, to === from ? -1 : Math.sign(to - from));
      }
      const yaw = this.slots[to]?.motion.yaw; // the short way round to the front
      if (yaw) yaw.x -= 2 * Math.PI * Math.round(yaw.x / (2 * Math.PI));
      this.turnedByHand = this.held = false;
      this.setZoom(1);
    }
    if (key !== this.active) this.result = null;
    this.active = key;
    this.mode = mode;
    this.sync();
  }

  /** The specimen under the pointer or focus while picking; it turns to the front. null: the chosen one does. */
  setHover(key: TemplateKey | null): void {
    if (key === this.hovered) return;
    const from = this.index(this.hovered ?? this.active), to = this.index(key ?? this.active);
    this.hovered = key;
    if (this.mode === 'pick' && from >= 0 && to >= 0 && from !== to && !this.reduce.matches) {
      kick(this.slots.map((s) => s.motion), to, Math.sign(to - from));
    }
  }

  setParams(key: TemplateKey, params: Params): void {
    const s = this.slots[this.index(key)];
    if (!s?.setParams(params)) return;
    if (this.shown?.slot === s && this.wanted() !== s) this.drop(); // the old result was only fading out
  }

  /** Puts a decoded ANSYS result on the chosen specimen, or takes it off (null). `kind`: 'vonmises', 'plastic' or
   *  'deform'. A new `scene` object spreads its colours from the middle; another `kind` only recolours. */
  setResult(scene: Scene3D | null, kind: string): void {
    this.result = scene && this.active ? { key: this.active, scene, kind } : null;
    this.stale = true;
    this.sync();
  }

  /** Fractional index on the case's curve; for the plate the load itself, 0..1. Kept for later results; starts at the end. */
  setLoad(x: number): void {
    if (x === this.load) return;
    this.load = x;
    this.stale = true;
  }

  /** İçini göster: a round result with a quarter taken out */
  setCut(on: boolean): void {
    this.cut = on;
    this.sync();
  }

  setZoom(z: number): void {
    const to = clamp(z, 1, MAX_ZOOM);
    if (to === this.zoomTo && to === z) return;
    this.zoomTo = to;
    this.zoomCbs.forEach((cb) => cb(to));
  }

  /** Arrow keys: turns the chosen specimen, 1 = one key press to the right. */
  turn(dx: number): void {
    const m = this.slots[this.index(this.active)]?.motion;
    if (!m || this.mode === 'pick') return;
    this.turnedByHand = true;
    if (this.reduce.matches) { m.yaw.x += dx * 0.35; m.yaw.v = 0; } else m.yaw.v = dx * 4;
  }

  /** Dragging on `el` turns the chosen specimen and the wheel zooms. Returns the function that detaches. */
  attachDrag(el: HTMLElement): () => void {
    const chosen = () => (this.mode === 'pick' ? undefined : this.slots[this.index(this.active)]?.motion);
    const detach = dragOn(el, {
      hold: (down, resting) => {
        const m = chosen();
        this.held = down && !!m;
        if (!m) return;
        if (down) this.turnedByHand = true;
        if (down || resting || this.reduce.matches) m.yaw.v = 0;
      },
      move: (dx, dy, dt) => {
        const m = chosen();
        if (!m || !this.held) return;
        const yaw = dx * 0.011;
        m.yaw.x += yaw;
        m.yaw.v = clamp(m.yaw.v * 0.6 + (yaw / dt) * 0.4, -14, 14);
        m.tilt.x = clamp(m.tilt.x + dy * 0.006, -TILT, TILT);
        m.tilt.v = 0;
        if (!this.reduce.matches && this.mode !== 'result') m.swing.v += yaw * 0.35;
      },
      zoomBy: (f) => {
        if (!chosen()) return false;
        this.setZoom(this.zoomTo * f);
        return true;
      },
    });
    this.cleanup.push(detach);
    return () => {
      detach();
      this.cleanup = this.cleanup.filter((fn) => fn !== detach);
    };
  }

  /** Called with every specimen's place when one of them moved. Returns the function that stops it. */
  onLayout(cb: (places: Place[]) => void): () => void { this.layout = ''; return listen(this.layoutCbs, cb); }
  onZoom(cb: (z: number) => void): () => void { return listen(this.zoomCbs, cb); }
  onLost(cb: () => void): () => void { return listen(this.lostCbs, cb); }

  /** Frees everything, the canvas's WebGL context too: the canvas cannot carry another stage. */
  destroy(): void {
    cancelAnimationFrame(this.request);
    this.cleanup.splice(0).forEach((fn) => fn());
    this.drop();
    this.slots.splice(0).forEach((s) => this.remove(s));
    this.common.dispose();
    this.renderer?.dispose();
    this.renderer?.forceContextLoss();
    this.renderer = null;
    [this.layoutCbs, this.zoomCbs, this.lostCbs].forEach((s) => s.clear());
  }

  private lose(): void {
    if (!this.renderer) return;
    cancelAnimationFrame(this.request);
    this.renderer.dispose();
    this.renderer = null;
    this.lostCbs.forEach((cb) => cb());
  }

  private index(key: TemplateKey | null): number { return this.slots.findIndex((s) => s.key === key); }

  private remove(s: Specimen): void {
    if (this.shown?.slot === s) this.drop();
    s.dispose();
  }

  /** the specimen that should carry the result now */
  private wanted(): Specimen | null {
    const r = this.result;
    return r && this.mode === 'result' && r.key === this.active ? this.slots[this.index(r.key)] ?? null : null;
  }

  /** Brings the drawn body in line with result, mode and cut. */
  private sync(): void {
    const slot = this.wanted(), scene = this.result?.scene, old = this.shown;
    if (!slot || !scene) {
      if (old && old.slot.motion.reveal > 0) old.body.pose(null, null); // unloaded at once, then the colours leave
      else if (old) this.drop();
      return;
    }
    const cut = this.cut && scene.shape === 'revolve'; // only a round body can be opened
    if (old?.slot === slot && old.scene === scene && old.cut === cut) {
      this.stale = true; // it may have been unloaded on its way out
      return;
    }
    const again = old?.slot === slot && old.scene === scene;
    this.drop();
    if (!again) slot.motion.reveal = 0;
    const n = scene.points.length / 3;
    this.shown = { slot, scene, cut, body: resultBody(scene, cut), u: new Float32Array(3 * n), v: new Float32Array(n) };
    slot.show(this.shown.body);
    this.stale = true;
  }

  private drop(): void {
    if (!this.shown) return;
    const { slot, body } = this.shown;
    this.shown = null;
    slot.show(slot.plain);
    body.geometry.dispose();
  }

  private resize(): void {
    const { clientWidth: w, clientHeight: h } = this.canvas;
    if (!this.renderer || !w || !h) return;
    this.width = w;
    this.height = h;
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.draw(); // setSize cleared the canvas
  }

  private run(): void {
    cancelAnimationFrame(this.request);
    if (!this.renderer || document.hidden || !this.canvas.clientWidth) return; // nobody sees it: no work
    this.last = performance.now();
    const next = (now: number) => {
      this.request = requestAnimationFrame(next);
      const dt = clamp((now - this.last) / 1000, 0, 0.05);
      this.last = now;
      this.advance(dt);
      this.draw();
    };
    this.request = requestAnimationFrame(next);
  }

  private advance(dt: number): void {
    const slot = this.wanted(), all = this.slots.map((s) => s.motion), calm = this.reduce.matches;
    const active = this.index(this.active), hovered = this.index(this.hovered);
    const now: Scenario = {
      mode: this.mode, active, facing: hovered >= 0 ? hovered : active, calm,
      width: (2 * EYE * Math.tan(HALF_VIEW) * this.width) / this.height, narrow: this.width < NARROW,
      turned: this.turnedByHand, held: this.held, coloured: slot !== null,
    };
    const n = Math.max(1, Math.ceil(dt / 0.008));
    for (let i = 0; i < n; i++) {
      step(all, now, dt / n);
      spring(this.zoomNow, this.zoomTo, 60, 15, dt / n, calm);
    }
    this.clock += dt;
    const shown = this.shown;
    if (!shown) return;
    if (!slot) { if (shown.slot.motion.reveal <= 0) this.drop(); } else if (this.stale) {
      poseAt(shown.scene, this.result!.kind, this.load, shown.u, shown.v);
      shown.body.pose(shown.u, shown.v);
      this.stale = false;
    }
  }

  private draw(): void {
    if (!this.renderer) return;
    for (const s of this.slots) s.place(this.clock, this.reduce.matches, this.width < NARROW);
    const m = this.slots[this.index(this.active)]?.motion, z = this.zoomNow.x, q = 1 - 1 / z;
    this.camera.position.set((m?.x.x ?? 0) * q, (m?.y.x ?? 0) * q, EYE / z); // zooms in on the chosen one, which keeps its place
    this.tellLayout();
    this.renderer.render(this.common.scene, this.camera);
  }

  private tellLayout(): void {
    if (!this.layoutCbs.size || !this.slots.length) return;
    const focal = this.height / 2 / Math.tan(HALF_VIEW);
    const places = this.slots.map((s) => s.screen(this.camera.position, focal, this.width, this.height));
    const now = JSON.stringify(places);
    if (now === this.layout) return;
    this.layout = now;
    this.layoutCbs.forEach((cb) => cb(places));
  }
}

function listen<T>(set: Set<T>, cb: T): () => void {
  set.add(cb);
  return () => set.delete(cb);
}
