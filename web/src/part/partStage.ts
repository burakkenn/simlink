/** The stage of "Kendi parçan": the file sign while picking, then the part with its marks, then the part with its
 *  ANSYS colours. It has a canvas of its own; the specimens' stage (stage/stage.ts) never sees the part.
 *  Without WebGL `ok` is false and every method is still safe to call. */
import * as THREE from 'three';
import { skin, type Body } from '../stage/body';
import { dragOn, TURN } from '../stage/drag';
import { clamp } from '../stage/motion';
import { poseAt } from '../stage/result';
import { light, metal, type Metal } from '../stage/shading';
import { AimArrow } from './aim';
import type { Edge, Face } from './api';
import type { Dot } from './live';
import { arrows, solidOf, spots, type Arrow, type PartScene, type PartShape, turned } from './shape';
import { SIGN, stepSign } from './sign';

export type StageMode = 'pick' | 'setup' | 'result';
export interface Mark { face: Face; text: string; at?: number[][] }
export interface LoadMark extends Mark { arrows: Arrow[] }
export interface Marks { fixed: Mark[]; loads: LoadMark[]; changed?: Mark[]; weight: { text: string; arrow: Arrow } | null }
export interface Box { left: number; top: number; width: number; height: number }

const FIX = '#3f54b8', LOAD = '#ff6b2c';
const EYE = 12, HALF = EYE * Math.tan(Math.PI / 12); // camera distance; half the height it sees
const ROUND = 4; // the part's diagonal on the stage at scale 1
const FRONT = { yaw: -0.62, tilt: 0.36 };
const MAX_ZOOM = 4;

/** An arrow, where its tip stands on the unloaded part, and the point of the result it goes with (-1: no result) */
interface Push { group: THREE.Group; home: THREE.Vector3; node: number }
/** push: the label goes with this arrow */
interface Tag { el: HTMLElement; line: HTMLElement | null; at: THREE.Vector3[]; now: THREE.Vector3 | null; push: Push | null }

export interface Sizing { edges: Edge[]; old: PartShape | null; key: string | null; face: Face | null; text: string }

/** A load that is turned by hand (Canlı dene). at: the loaded face, dir: the way it is pushed, both on the stage; share × the
 *  value of a dot: 1 is the end of the colour scale; map: the dots stay; turnTo: the ball was dragged.
 *  tone: colours of the dots by their value; crack (Kırık dedektifi): the marked place as it is drawn, and the line from there */
export interface LiveLoad { at: THREE.Vector3; dir: THREE.Vector3; text: string; pin: string; dots: Dot[]; share: number; map: boolean; tone?: (v: number) => string; crack?: { line: THREE.Vector3[]; at: THREE.Vector3; text: string }; turnTo(dir: THREE.Vector3): void }

export class PartStage {
  private renderer: THREE.WebGLRenderer | null = null;
  private scene = new THREE.Scene();
  private camera = new THREE.PerspectiveCamera(30, 1, 0.1, 60);
  private turnable = new THREE.Group(); // place, size and turn of the part
  private sign = stepSign();
  private signShadow = shadow();
  private partShadow = shadow();
  private paintable = tinted();
  private coloured: Metal = metal();
  private arrowMaterial = new THREE.MeshStandardMaterial({ color: LOAD, emissive: LOAD, emissiveIntensity: 0.35, roughness: 0.5 });
  private ghost = new THREE.MeshBasicMaterial({ color: LOAD, transparent: true, opacity: 0.3, depthTest: false, depthWrite: false });
  private rod = new THREE.CylinderGeometry(1, 1, 1, 16);
  private head = new THREE.ConeGeometry(1, 1, 24);
  private arrowGroup = new THREE.Group();
  private ray = new THREE.Raycaster();

  private pushes: Push[] = [];
  private moved = new THREE.Vector3();
  private softArrow = new THREE.MeshStandardMaterial({ color: LOAD, emissive: LOAD, emissiveIntensity: 0.35, roughness: 0.5, transparent: true, opacity: 0.8 });
  private mode: StageMode = 'pick';
  private shape: PartShape | null = null;
  private plain: THREE.Mesh | null = null;
  private marks: Marks = { fixed: [], loads: [], weight: null };
  private tool: 'fix' | 'load' = 'fix';
  private tones: Map<number, [string, number]> | null = null;
  private faint = new THREE.MeshBasicMaterial({ color: '#8aa3bb', transparent: true, opacity: 0.12, depthWrite: false });
  private change: { group: THREE.Group; looks: { m: THREE.Material; full: number }[]; grown: number } | null = null;
  private rest: THREE.Mesh | null = null; // the parts of an assembly that are not coloured
  private hovered: number | null = null;
  private sizing: Sizing | null = null;
  private edges: { key: string; a: THREE.Vector3; b: THREE.Vector3 }[] = [];
  private bars = new THREE.Group();
  private old: THREE.Mesh | null = null;
  private barLook = new THREE.MeshBasicMaterial({ color: '#ff8a4c' });
  /** behind the part where both have the same surface */
  private veil = new THREE.MeshBasicMaterial({ color: '#a9c4dd', transparent: true, opacity: 0.2, depthWrite: false, polygonOffset: true, polygonOffsetFactor: 2, polygonOffsetUnits: 8 });
  private result: { scene: PartScene; body: Body; mesh: THREE.Mesh; u: Float32Array; v: Float32Array; top: number } | null = null;
  private kind = 'vonmises';
  private amount = 1;
  private stale = false;
  private seen = false; // one of several to compare is on screen: the next one stands the same way
  private words: (value: number, kind: string) => string = String;
  private live: LiveLoad | null = null;
  private aimed: AimArrow | null = null;
  private crackTag: Tag | null = null;
  private liveTag: Tag | null = null;
  private aiming = false;
  private lift = 0; // the ball needs room too: how far the part stands from the middle, mm
  private tags: Tag[] = [];
  private pin: Tag | null = null;
  private turnTag = 0;

  private yaw = FRONT.yaw; private tilt = FRONT.tilt; private speed = 0;
  private goal: { yaw: number; tilt: number } | null = null;
  private held = false;
  private zoom = 1;
  private x = 0; private y = 0; private size = 0; private signSize = 0;
  private placed = false;
  private area: HTMLElement | null = null;
  private width = 1; private height = 1;
  private clock = 0; private last = 0; private request = 0;
  private box = '';
  private cleanup: (() => void)[] = [];
  private reduce = matchMedia('(prefers-reduced-motion: reduce)');
  onlost: () => void = () => {};
  /** where the sign stands on screen */
  onsign: (box: Box) => void = () => {};

  /** `layer`: an element over the canvas for the labels */
  constructor(private canvas: HTMLCanvasElement, private layer: HTMLElement) {
    const gl = canvas.getContext('webgl2', { alpha: true, antialias: true, premultipliedAlpha: true });
    if (!gl) return;
    try {
      this.renderer = new THREE.WebGLRenderer({ canvas, context: gl, antialias: true, alpha: true });
      const room = light(this.scene, this.renderer);
      this.cleanup.push(() => room.dispose());
    } catch {
      this.renderer?.dispose();
      this.renderer = null;
      return;
    }
    this.camera.position.z = EYE;
    this.turnable.add(this.arrowGroup, this.bars);
    this.scene.add(this.turnable, this.sign, this.signShadow, this.partShadow);
    const on = (target: EventTarget, type: string, fn: () => void) => {
      target.addEventListener(type, fn);
      this.cleanup.push(() => target.removeEventListener(type, fn));
    };
    const theme = () => {
      const dark = document.documentElement.dataset.theme === 'dark';
      for (const s of [this.signShadow, this.partShadow]) s.material.opacity = dark ? 1 : 0.55;
    };
    theme();
    const themed = new MutationObserver(theme);
    themed.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    const sized = new ResizeObserver(() => { this.resize(); this.run(); }); // also when it is hidden or shown again
    sized.observe(canvas);
    this.cleanup.push(() => { themed.disconnect(); sized.disconnect(); });
    on(document, 'visibilitychange', () => this.run());
    on(canvas, 'webglcontextlost', () => { this.stop(); this.onlost(); });
    this.resize();
    this.run();
  }

  get ok(): boolean { return this.renderer !== null; }

  setMode(mode: StageMode): void {
    if (mode === this.mode) return;
    if (mode === 'pick') { this.zoom = 1; this.speed = 0; }
    this.mode = mode;
    this.hovered = null;
    this.sync();
  }

  setShape(shape: PartShape | null): void {
    if (shape === this.shape) return;
    const same = !!shape && shape.of === this.shape?.of; // other sizes: it stays as it is turned
    this.setResult(null, this.kind);
    if (this.rest) { this.turnable.remove(this.rest); this.rest = null; }
    if (this.plain) { this.turnable.remove(this.plain); this.plain.geometry.dispose(); this.plain = null; }
    this.shape = shape;
    this.marks = { fixed: [], loads: [], weight: null };
    if (!shape || !this.ok) return;
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(shape.position, 3));
    g.setAttribute('tint', new THREE.BufferAttribute(new Float32Array(4 * shape.pointFace.length), 4));
    g.setIndex(new THREE.BufferAttribute(shape.index, 1));
    g.computeVertexNormals();
    this.plain = new THREE.Mesh(g, this.paintable);
    this.plain.frustumCulled = false;
    this.turnable.add(this.plain);
    if (!same) { this.yaw = FRONT.yaw; this.tilt = FRONT.tilt; this.goal = null; this.speed = 0; this.zoom = 1; this.size = 0; }
    this.sync();
  }

  setMarks(marks: Marks, tool: 'fix' | 'load'): void {
    this.marks = marks;
    this.tool = tool;
    this.sync();
  }

  /** The colour and its strength of every face where the parts of an assembly are told apart */
  setTones(tones: Map<number, [string, number]> | null): void {
    if (!tones && !this.tones) return;
    this.tones = tones;
    this.paint();
  }

  /** Other sizes are being given: the edges that can be rounded, the part as in the file where it was taken away, the size of what is chosen. */
  setSizing(on: Sizing | null): void {
    if (!on && !this.sizing) return;
    this.sizing = on;
    this.bars.clear();
    if (this.old && this.old.userData.of !== on?.old) { this.turnable.remove(this.old); this.old.geometry.dispose(); this.old = null; }
    this.edges = [];
    if (on && this.ok && this.shape) {
      const { middle, diagonal } = this.shape, up = new THREE.Vector3(0, 1, 0);
      this.edges = on.edges.map((e) => { const [a, b] = e.ends.map((p) => turned(p.map((c, i) => c - middle[i]))); return { key: e.key, a, b }; });
      for (const { key, a, b } of this.edges) {
        const bar = new THREE.Mesh(this.rod, this.barLook), d = b.clone().sub(a), thick = (key === on.key ? 0.009 : 0.0045) * diagonal;
        bar.scale.set(thick, d.length(), thick);
        bar.position.copy(a).lerp(b, 0.5);
        bar.quaternion.setFromUnitVectors(up, d.normalize());
        this.bars.add(bar);
      }
      if (on.old && !this.old) {
        const g = new THREE.BufferGeometry();
        g.setAttribute('position', new THREE.BufferAttribute(on.old.position, 3));
        g.setIndex(new THREE.BufferAttribute(on.old.index, 1));
        this.old = new THREE.Mesh(g, this.veil);
        this.old.renderOrder = 2;
        this.old.userData.of = on.old;
        this.turnable.add(this.old);
      }
    }
    this.sync();
  }

  /** The face under the pointer, or chosen with the arrow keys */
  setHover(id: number | null): void {
    if (id === this.hovered) return;
    this.hovered = id;
    this.paint();
  }

  /** `words`: the label at the highest place */
  setResult(scene: PartScene | null, kind: string, words = this.words, still = false): void {
    this.words = words;
    const fresh = scene !== (this.result?.scene ?? null);
    this.stale = true;
    this.kind = kind;
    if (!fresh) return;
    if (this.result) { this.turnable.remove(this.result.mesh); this.result.body.geometry.dispose(); this.result = null; }
    if (scene && this.ok) {
      const body = skin(scene.points, scene.tris), mesh = new THREE.Mesh(body.geometry, this.coloured);
      mesh.frustumCulled = false;
      this.turnable.add(mesh);
      this.coloured.userData.uReveal.value = still && this.seen ? 1.1 : 0;
      this.result = { scene, body, mesh, u: new Float32Array(scene.points.length), v: new Float32Array(scene.points.length / 3), top: 0 };
      this.repose();
      this.sync();
      if (!this.live && !(still && this.seen)) this.look();
      this.seen = still;
    } else this.sync();
  }

  /** What comes on the part (green) and what is taken off (red) */
  setChange(on: { add: string | null; gone: string | null } | null): void {
    if (this.change) { this.turnable.remove(this.change.group); this.change.group.traverse((o) => { if (o instanceof THREE.Mesh || o instanceof THREE.LineSegments) { o.geometry.dispose(); o.material.dispose(); } }); this.change = null; }
    if (!on || !this.shape || !this.ok) return;
    const group = new THREE.Group(), looks: { m: THREE.Material; full: number }[] = [];
    for (const [data, colour, full] of [[on.add, '#17c47c', 1], [on.gone, '#ff4d4d', 0.5]] as const) {
      if (!data) continue;
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(solidOf(data, this.shape.middle), 3));
      g.computeVertexNormals();
      const m = new THREE.MeshStandardMaterial({ color: colour, emissive: colour, emissiveIntensity: 0.3, roughness: 0.6, transparent: true, opacity: 0, depthWrite: full === 1, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -4 });
      const rim = new THREE.LineBasicMaterial({ color: full === 1 ? '#0a5c3a' : '#ff8a8a', transparent: true, opacity: 0 });
      const body = new THREE.Mesh(g, m), lines = new THREE.LineSegments(new THREE.EdgesGeometry(g, 25), rim);
      body.frustumCulled = lines.frustumCulled = false; body.renderOrder = 1; lines.renderOrder = 2;
      group.add(body, lines); looks.push({ m, full }, { m: rim, full: 0.9 });
    }
    this.turnable.add(group);
    this.change = { group, looks, grown: 0 };
  }

  private crackLine: THREE.Group | null = null;
  private crackOf: THREE.Vector3[] | null = null;
  /** A dark line with a white rim, over the colours of the result */
  private drawCrack(line: THREE.Vector3[] | null): void {
    if (line === this.crackOf) return;
    this.crackOf = line;
    if (this.crackLine) { this.turnable.remove(this.crackLine); this.crackLine.traverse((o) => { if (o instanceof THREE.Mesh) { o.geometry.dispose(); o.material.dispose(); } }); this.crackLine = null; }
    if (!line || line.length < 2 || !this.shape) return;
    const path = new THREE.CatmullRomCurve3(line, false, 'centripetal'), r = (this.width < 1000 ? 0.009 : 0.0065) * this.shape.diagonal, tube = (wide: number) => new THREE.TubeGeometry(path, 160, wide, 12);
    this.crackLine = new THREE.Group().add(new THREE.Mesh(tube(1.7 * r), new THREE.MeshBasicMaterial({ color: '#ffffff', side: THREE.BackSide })), new THREE.Mesh(tube(r), new THREE.MeshBasicMaterial({ color: '#0a0a0c' })));
    this.turnable.add(this.crackLine);
  }

  setLive(on: LiveLoad | null): void {
    if (!on && !this.live) return;
    const fresh = !this.live;
    this.live = on;
    this.stale = true;
    this.drawCrack(on?.crack?.line ?? null);
    if (!on) {
      this.crackTag = null;
      if (this.aimed) { this.turnable.remove(this.aimed.group); this.aimed.dispose(); }
      this.aimed = this.liveTag = null;
      this.aiming = false;
      this.sync();
      return;
    }
    if (!this.ok || !this.shape) return;
    if (!this.aimed) this.turnable.add((this.aimed = new AimArrow(this.shape.diagonal, LOAD)).group);
    this.aimed.place(on.at, on.dir);
    this.aimed.paint(on.dots, on.share, on.map || this.aiming, on.tone);
    if (this.crackTag && on.crack) { this.crackTag.at = [on.crack.at]; this.crackTag.now = on.crack.at; }
    if (fresh || !this.liveTag || !!on.crack !== !!this.crackTag) this.sync();
    else if (this.liveTag.el.textContent !== on.text) this.liveTag.el.textContent = on.text;
  }
  /** On the canvas: the ball, the loaded face, and how far apart they are when the arrow lies square to the view; z: the ball stands before the face */
  private ball(): { x: number; y: number; cx: number; cy: number; r: number; z: number } | null {
    const { live, aimed } = this;
    if (!live || !aimed) return null;
    this.turnable.updateMatrixWorld();
    const c = this.world(live.at), b = this.world(live.at.clone().addScaledVector(live.dir, -aimed.reach)), z = b.z - c.z;
    const side = this.project(c.clone().add(new THREE.Vector3(aimed.reach * this.turnable.scale.x, 0, 0))), p = this.project(b), m = this.project(c);
    return { x: p.x, y: p.y, cx: m.x, cy: m.y, r: side.x - m.x, z };
  }
  /** A finger or the mouse on the ball: the load turns, not the part. */
  private dragBall(el: HTMLElement): () => void {
    let finger: number | null = null, back = false, dx = 0, dy = 0;
    const at = (e: PointerEvent) => { const r = this.canvas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    const on = (e: PointerEvent) => { const b = this.ball(), [x, y] = at(e); return b && Math.hypot(x - b.x, y - b.y) < (e.pointerType === 'mouse' ? 26 : 38) ? b : null; };
    const down = (e: PointerEvent) => {
      const b = finger === null && e.button === 0 ? on(e) : null, [x, y] = at(e);
      if (!b) return;
      e.stopImmediatePropagation();
      finger = e.pointerId; dx = b.x - x; dy = b.y - y; back = b.z < 0;
      el.setPointerCapture(finger);
      this.aiming = true; this.goal = null; this.speed = 0;
      this.live!.turnTo(this.live!.dir.clone());
    };
    const move = (e: PointerEvent) => {
      if (finger === null) { if (this.live && e.pointerType === 'mouse' && !this.held) el.style.cursor = on(e) ? 'move' : ''; return; }
      if (e.pointerId !== finger) return;
      e.stopImmediatePropagation();
      const b = this.ball(), [x, y] = at(e);
      if (!b) return;
      let u = (x + dx - b.cx) / b.r, v = -(y + dy - b.cy) / b.r;
      const l = Math.hypot(u, v);
      if (l >= 1) { u /= l; v /= l; back = false; } // past the rim it comes to the front
      const w = Math.sqrt(Math.max(0, 1 - u * u - v * v)) * (back ? -1 : 1);
      this.live!.turnTo(new THREE.Vector3(-u, -v, -w).applyQuaternion(this.turnable.quaternion.clone().invert()).normalize());
    };
    const up = (e: PointerEvent) => {
      if (e.pointerId !== finger) return;
      e.stopImmediatePropagation();
      finger = null;
      this.aiming = false;
      if (this.live) this.aimed?.paint(this.live.dots, this.live.share, this.live.map, this.live.tone);
    };
    const all = { pointerdown: down, pointermove: move, pointerup: up, pointercancel: up, lostpointercapture: up };
    for (const [type, fn] of Object.entries(all)) el.addEventListener(type, fn as EventListener);
    return () => { for (const [type, fn] of Object.entries(all)) el.removeEventListener(type, fn as EventListener); };
  }

  /** the share of the load, 0..1 */
  setAmount(x: number): void {
    if (x === this.amount) return;
    this.amount = x;
    this.stale = true;
  }

  /** Arrow keys, 1 = one press to the right */
  turn(dx: number): void {
    this.goal = null;
    if (this.reduce.matches) this.yaw += dx * 0.35; else this.speed = dx * 2.2;
  }
  /** Turns the part until the face can be seen. */
  /** turns until that place is seen */
  showPlace(at: THREE.Vector3, normal: THREE.Vector3): void { this.aim(at, normal); }
  show(face: Face): void {
    const [s] = this.shape ? spots(this.shape, face, 1) : [];
    if (s) this.aim(s.at, s.normal);
  }

  /** `el` lies over the part: dragging turns it, the wheel zooms, a tap picks a face. Returns the function that lets go. */
  attach(el: HTMLElement, on: { tap(id: number): void; hover(id: number | null): void; edge?(key: string): void;
    /** a tap on the result is a place of it, not a face */
    spot?(p: THREE.Vector3): void }): () => void {
    this.area = el;
    this.placed = false;
    const freeBall = this.dragBall(el); // before the others: what takes the ball does not turn the part
    const free = dragOn(el, {
      hold: (down) => {
        this.held = down;
        if (down) this.goal = null;
        this.speed = 0;
      },
      move: (dx, dy) => {
        if (!this.held) return;
        this.yaw += dx * TURN;
        this.tilt = clamp(this.tilt + dy * 0.0056, -1.4, 1.4);
      },
      zoomBy: (f) => { this.zoom = clamp(this.zoom * f, 1, MAX_ZOOM); return true; },
    });
    let from: [number, number] | null = null, over = 0;
    const down = (e: PointerEvent) => { from = e.button === 0 ? [e.clientX, e.clientY] : null; };
    const up = (e: PointerEvent) => {
      const still = from && Math.hypot(e.clientX - from[0], e.clientY - from[1]) < 6;
      from = null;
      if (still && on.spot) { const p = this.spotAt(e.clientX, e.clientY); if (p) on.spot(p); return; }
      if (!still || this.mode !== 'setup') return;
      this.speed = 0;
      const edge = this.edgeAt(e.clientX, e.clientY);
      if (edge) { on.edge?.(edge); return; }
      const id = this.near(e.clientX, e.clientY);
      if (id !== null) on.tap(id);
    };
    const move = (e: PointerEvent) => {
      if (from || e.pointerType !== 'mouse' || this.mode !== 'setup') return;
      cancelAnimationFrame(over);
      over = requestAnimationFrame(() => {
        const id = this.faceAt(e.clientX, e.clientY);
        el.style.cursor = id === null ? '' : 'pointer';
        on.hover(id);
      });
    };
    const leave = () => { cancelAnimationFrame(over); el.style.cursor = ''; on.hover(null); };
    el.addEventListener('pointerdown', down);
    el.addEventListener('pointerup', up);
    el.addEventListener('pointermove', move);
    el.addEventListener('pointerleave', leave);
    return () => {
      freeBall();
      free();
      cancelAnimationFrame(over);
      el.removeEventListener('pointerdown', down);
      el.removeEventListener('pointerup', up);
      el.removeEventListener('pointermove', move);
      el.removeEventListener('pointerleave', leave);
      if (this.area === el) this.area = null;
    };
  }

  /** the place of the drawn part that is there */
  private spotAt(clientX: number, clientY: number): THREE.Vector3 | null {
    const body = this.result?.mesh ?? this.plain, r = this.canvas.getBoundingClientRect();
    if (!body) return null;
    this.turnable.updateMatrixWorld();
    this.ray.far = Infinity;
    this.ray.setFromCamera(new THREE.Vector2(((clientX - r.left) / r.width) * 2 - 1, 1 - ((clientY - r.top) / r.height) * 2), this.camera);
    const hit = this.ray.intersectObject(body, false)[0];
    return hit ? this.turnable.worldToLocal(hit.point.clone()) : null;
  }
  faceAt(clientX: number, clientY: number): number | null {
    if (!this.plain || !this.shape) return null;
    const r = this.canvas.getBoundingClientRect();
    this.turnable.updateMatrixWorld();
    this.ray.far = Infinity;
    this.ray.setFromCamera(new THREE.Vector2(((clientX - r.left) / r.width) * 2 - 1, 1 - ((clientY - r.top) / r.height) * 2), this.camera);
    const hit = this.ray.intersectObject(this.plain, false)[0];
    return hit?.faceIndex == null ? null : this.shape.triFace[hit.faceIndex];
  }
  /** Where a face is on screen; null: it cannot be seen from here */
  screenOf(face: Face): { x: number; y: number } | null {
    if (!this.shape || !this.plain) return null;
    for (const s of spots(this.shape, face, 12)) {
      const p = this.project(this.world(s.at));
      if (this.faceAt(p.x, p.y) === face.id) return p;
    }
    return null;
  }

  destroy(): void {
    this.stop();
    this.setChange(null);
    this.setLive(null);
    this.setResult(null, this.kind);
    this.setShape(null);
    this.layer.replaceChildren();
    this.scene.traverse((o) => {
      if (!(o instanceof THREE.Mesh)) return;
      o.geometry.dispose();
      (o.material as THREE.Material).dispose();
    });
    [this.paintable, this.faint, this.coloured, this.arrowMaterial, this.softArrow, this.ghost, this.rod, this.head, this.veil, this.barLook, shadowMap()].forEach((d) => d.dispose());
  }

  private stop(): void {
    cancelAnimationFrame(this.request);
    this.cleanup.splice(0).forEach((fn) => fn());
    this.renderer?.dispose();
    this.renderer?.forceContextLoss();
    this.renderer = null;
    this.layer.replaceChildren();
    this.tags = [];
    this.pin = null;
  }

  /** a tap in a hole or just beside a small face still means that face */
  /** The edge under a tap or right beside it */
  edgeAt(clientX: number, clientY: number): string | null {
    const r = this.canvas.getBoundingClientRect(), x = clientX - r.left, y = clientY - r.top, n = 24;
    let best = 10, found: string | null = null;
    for (const { key, a, b } of this.edges) {
      const at = Array.from({ length: n + 1 }, (_, i) => a.clone().lerp(b, i / n)), on = at.map((p) => this.project(this.world(p)));
      for (let i = 0; i < n; i++) {
        const p = on[i], dx = on[i + 1].x - p.x, dy = on[i + 1].y - p.y;
        const q = Math.min(1, Math.max(0, ((x - p.x) * dx + (y - p.y) * dy) / (dx * dx + dy * dy || 1))), d = Math.hypot(p.x + q * dx - x, p.y + q * dy - y);
        if (d < best && !this.hidden(at[i].clone().lerp(at[i + 1], q))) { best = d; found = key; }
      }
    }
    return found;
  }
  private near(x: number, y: number): number | null {
    const here = this.faceAt(x, y);
    if (here !== null) return here;
    for (const d of [6, 12]) {
      for (let i = 0; i < 8; i++) {
        const id = this.faceAt(x + d * Math.cos((i * Math.PI) / 4), y + d * Math.sin((i * Math.PI) / 4));
        if (id !== null) return id;
      }
    }
    return null;
  }

  // ---------------------------------------------------------------- what is drawn
  /** Which body, arrows and labels are there now. */
  private sync(): void {
    if (!this.ok) return;
    const colours = this.mode === 'result' && !!this.result;
    if (this.plain) this.plain.visible = !colours;
    if (this.result) this.result.mesh.visible = colours;
    this.arrowGroup.clear();
    this.pushes = [];
    this.layer.replaceChildren();
    this.tags = [];
    this.pin = null;
    if (this.rest) { this.turnable.remove(this.rest); this.rest = null; }
    const some = colours && !!this.result!.scene.only;
    if (some && this.plain) {
      this.rest = new THREE.Mesh(this.plain.geometry, this.faint);
      this.rest.frustumCulled = false;
      this.rest.renderOrder = 2;
      this.turnable.add(this.rest);
    }
    if (this.sizing?.text && this.mode === 'setup' && this.shape) {
      const { key, face, text } = this.sizing, line = this.edges.find((e) => e.key === key);
      const at = line ? [0.5, 0.2, 0.8].map((q) => line.a.clone().lerp(line.b, q)) : face ? spots(this.shape, face, 8).map((s) => s.at) : [];
      if (at.length) this.tags.push(this.tag(text, 'pin', at, true));
    }
    if (some) this.pin = this.tag('', 'pin', [], true);
    else if (this.shape && this.mode !== 'pick') {
      for (const m of this.marks.loads) {
        const [push] = m.arrows.map((a) => this.arrow(a)), [a] = m.arrows;
        if (a && (!this.marks.changed || this.width >= 1000)) this.tags.push(this.tag(m.text, 'load', [a.tip.clone().addScaledVector(a.dir, -1.12 * a.long)], false, push));
      }
      if (this.marks.weight) { // its tail is at the part: the label goes past the tip
        const { text, arrow: a } = this.marks.weight, push = this.arrow(a);
        this.tags.push(this.tag(text, 'load', [a.tip.clone().addScaledVector(a.dir, 0.2 * a.long)], false, push));
      }
      if ((!this.live && !this.marks.changed) || this.width >= 1000) for (const m of this.marks.fixed) this.tags.push(this.tag(m.text, 'fix', spots(this.shape, m.face, 8).map((s) => s.at), true));
      for (const m of this.marks.changed ?? []) this.tags.push(this.tag(m.text, 'chg', m.at?.map((p) => turned(p.map((c, i) => c - this.shape!.middle[i]))) ?? spots(this.shape, m.face, 8).map((s) => s.at), true));
      if (colours) this.pin = this.tag('', 'pin', [], true);
    }
    this.crackTag = this.live?.crack ? this.tag(this.live.crack.text, 'crack', [this.live.crack.at], true) : null;
    if (this.crackTag) this.tags.push(this.crackTag);
    this.liveTag = this.live && colours ? this.tag(this.live.text, 'load', [this.live.at], false) : null;
    if (this.liveTag) this.tags.push(this.liveTag);
    this.paint();
  }

  private paint(): void {
    if (!this.plain || !this.shape) return;
    const of = new Map<number, number[]>(), rgb = (c: string, a: number) => [...new THREE.Color(c).toArray(), a];
    this.tones?.forEach(([c, a], f) => of.set(f, rgb(c, a)));
    if (this.mode === 'setup' && !this.tones && this.hovered !== null) of.set(this.hovered, rgb(this.tool === 'fix' ? FIX : LOAD, 0.62));
    if (this.mode !== 'pick' && !this.tones) {
      for (const m of this.marks.fixed) of.set(m.face.id, rgb(FIX, 0.88));
      for (const m of this.marks.loads) of.set(m.face.id, rgb(LOAD, 0.88));
    }
    const tint = this.plain.geometry.getAttribute('tint') as THREE.BufferAttribute, none = [0, 0, 0, 0];
    this.shape.pointFace.forEach((f, i) => (tint.array as Float32Array).set(of.get(f) ?? none, 4 * i));
    tint.needsUpdate = true;
  }

  /** Also seen, faintly, where the part hides it; on a result it lets the colours through */
  private arrow({ tip, dir, long }: Arrow): Push {
    const g = new THREE.Group(), thin = 0.05 * long;
    for (const m of [this.mode === 'result' ? this.softArrow : this.arrowMaterial, this.ghost]) {
      const rod = new THREE.Mesh(this.rod, m), head = new THREE.Mesh(this.head, m);
      rod.scale.set(thin, 0.72 * long, thin);
      rod.position.y = -0.64 * long;
      head.scale.set(2.8 * thin, 0.3 * long, 2.8 * thin);
      head.position.y = -0.15 * long;
      g.add(rod, head);
    }
    g.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
    g.position.copy(tip);
    this.arrowGroup.add(g);
    const push = { group: g, home: tip.clone(), node: this.node(tip) };
    this.pushes.push(push);
    return push;
  }

  private tag(text: string, kind: 'fix' | 'load' | 'pin' | 'chg' | 'crack', at: THREE.Vector3[], lead: boolean, push: Push | null = null): Tag {
    const el = document.createElement('span'), line = lead ? document.createElement('i') : null;
    el.textContent = text;
    el.className = kind;
    if (line) line.className = kind;
    this.layer.append(...(line ? [line, el] : [el]));
    return { el, line, at, now: at[0] ?? null, push };
  }

  /** the point of the result nearest to a place of the part */
  private node(at: THREE.Vector3): number {
    const p = this.mode === 'result' ? this.result?.scene.points : null;
    if (!p) return -1;
    let best = -1, near = Infinity;
    for (let i = 0; i < p.length; i += 3) {
      const d = (p[i] - at.x) ** 2 + (p[i + 1] - at.y) ** 2 + (p[i + 2] - at.z) ** 2;
      if (d < near) { near = d; best = i; }
    }
    return best;
  }

  private repose(): void {
    const r = this.result;
    if (!r) return;
    poseAt(r.scene, this.kind, this.amount, r.u, r.v);
    r.body.pose(r.u, r.v);
    r.top = r.scene.peak[this.kind].point;
    if (r.scene.frames.length > 1) r.v.forEach((v, i) => { if (v > r.v[r.top]) r.top = i; }); // it moves when the load goes
    r.body.geometry.boundingSphere = r.body.geometry.boundingBox = null;
    this.stale = false;
  }

  /** The highest place of the result as it is drawn now */
  private peak(): THREE.Vector3 | null {
    const r = this.result;
    if (!r) return null;
    const i = 3 * r.top;
    return new THREE.Vector3().fromArray(r.scene.points, i).add(new THREE.Vector3().fromArray(r.u, i));
  }

  /** Turns to the highest stress. */
  private look(): void {
    const r = this.result, at = this.peak();
    if (!r || !at) return;
    const { position, normal } = r.body.geometry.attributes, n = new THREE.Vector3(), p = new THREE.Vector3();
    for (let i = 0; i < position.count; i++) {
      if (p.fromBufferAttribute(position, i).distanceToSquared(at) < 1e-12) n.add(p.fromBufferAttribute(normal, i));
    }
    this.aim(at, n.normalize());
  }

  /** Of a few views, the nearest to the usual one that shows the place. */
  private aim(at: THREE.Vector3, normal: THREE.Vector3): void {
    if (!this.shape) return;
    const { yaw, tilt } = this, [a, , c] = this.shape.half, n = new THREE.Vector3();
    let best: { cost: number; yaw: number; tilt: number } | null = null;
    this.turnable.scale.setScalar(((this.size || 0.2) * ROUND) / this.shape.diagonal); // as advance() draws it
    for (const t of [FRONT.tilt, 0.7, -0.5]) {
      for (let k = -12; k < 12; k++) {
        const q = FRONT.yaw + (k * Math.PI) / 12;
        this.turnable.rotation.set(t, q, 0);
        this.turnable.updateMatrixWorld();
        const facing = n.copy(normal).applyQuaternion(this.turnable.quaternion).z;
        const long = (a * Math.abs(Math.cos(q)) + c * Math.abs(Math.sin(q))) / Math.hypot(a, c); // a long part is not seen from its end
        const cost = Math.max(0, 0.3 - facing) * 4 + (1 - long) * 6 + Math.abs(q - FRONT.yaw) * 0.3 + (t === FRONT.tilt ? 0 : 0.3);
        if (best && cost >= best.cost) continue;
        if (!this.hidden(at)) best = { cost, yaw: q, tilt: t };
      }
    }
    this.turnable.rotation.set(tilt, yaw, 0);
    if (!best) return;
    best.yaw += 2 * Math.PI * Math.round((yaw - best.yaw) / (2 * Math.PI)); // the short way round
    this.goal = best;
    this.speed = 0;
  }

  // ---------------------------------------------------------------- every frame
  private resize(): void {
    const { clientWidth: w, clientHeight: h } = this.canvas;
    if (!this.renderer || !w || !h) return;
    this.width = w; this.height = h;
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.placed = false;
    this.advance(0);
  }

  private run(): void {
    cancelAnimationFrame(this.request);
    if (!this.renderer || document.hidden || !this.canvas.clientWidth) return; // nobody sees it: no work
    this.last = performance.now();
    const next = (now: number) => {
      this.request = requestAnimationFrame(next);
      if (this.resting && now - this.last < 200) return;
      const dt = clamp((now - this.last) / 1000, 0, 0.05);
      this.last = now;
      this.advance(dt);
    };
    this.request = requestAnimationFrame(next);
  }

  /** While a part is solved the processor belongs to Gmsh and ANSYS: it stops floating and is drawn only now and then. */
  quiet = false;
  private sway = 1;
  private get resting(): boolean {
    return this.quiet && this.sway < 0.02 && !this.held && !this.goal && Math.abs(this.speed) < 0.01;
  }

  private advance(dt: number): void {
    if (!this.renderer) return;
    const calm = this.reduce.matches, { width: W, height: H } = this, unit = H / (2 * HALF), narrow = W < 1000;
    const ease = (speed: number) => (calm || !this.placed ? 1 : 1 - Math.exp(-dt * speed));
    const to = (a: number, b: number, speed: number) => a + (b - a) * ease(speed);
    this.clock += dt;
    this.sway = to(this.sway, this.quiet ? 0 : 1, 3);
    const wave = (period: number, by: number) => (calm ? 0 : Math.sin((this.clock * 1000) / period + 4) * by * this.sway);

    const picking = this.mode === 'pick';
    this.signSize = to(this.signSize, picking ? Math.min((H * (narrow ? 0.42 : 0.5)) / unit / 2.6, (W * 0.62) / unit / 1.9) : 0, 9);
    const signY = (1 - (narrow ? 0.4 : 0.44) * 2) * HALF;
    this.sign.visible = this.signShadow.visible = this.signSize > 0.01;
    this.sign.position.set(0, signY + wave(1400, 0.04), 0);
    this.sign.scale.setScalar(this.signSize);
    this.sign.rotation.set(0.13, -0.42 + wave(2600, 0.14), 0);
    this.signShadow.position.set(0, signY - 1.72 * this.signSize, -0.5);
    this.signShadow.scale.set(2.3 * this.signSize, 0.5 * this.signSize, 1);

    if (this.shape) {
      const r = this.area?.getBoundingClientRect(), low = this.mode === 'result' ? 46 : 0;
      const [cx, cy, w, h] = r ? [r.left + r.width / 2, r.top + (r.height - low) / 2, r.width, r.height - low] : [W / 2, H / 2, W, H];
      const fit = picking || !r ? 0 : this.fill(w, h) / unit;
      this.size = to(this.size, fit * this.zoom, 7);
      if (r) { this.x = to(this.x, ((cx / W) * 2 - 1) * HALF * (W / H), 7); this.y = to(this.y, (1 - (cy / H) * 2) * HALF, 7); }
      if (this.goal && !this.held) {
        this.yaw = to(this.yaw, this.goal.yaw, 5);
        this.tilt = to(this.tilt, this.goal.tilt, 5);
        if (Math.abs(this.yaw - this.goal.yaw) + Math.abs(this.tilt - this.goal.tilt) < 0.004) this.goal = null;
      } else if (!this.held) { this.yaw += this.speed * dt; this.speed *= Math.exp(-dt * 3); }
      const mm = ROUND / this.shape.diagonal, s = Math.max(this.size * mm, 1e-6);
      this.turnable.visible = this.partShadow.visible = this.size > 0.01;
      const [under, over] = this.live ? this.span() : [0, 0];
      this.lift = to(this.lift, -(under + over) / 2, 7);
      this.turnable.position.set(this.x, this.y + s * this.lift * Math.cos(this.tilt) + (this.mode === 'setup' ? wave(1400, 0.03) : 0), 0);
      this.turnable.rotation.set(this.tilt, this.yaw, 0);
      this.turnable.scale.setScalar(s);
      const [a, b, c] = this.shape.half;
      this.partShadow.position.set(this.x, this.y + s * (this.lift - b - 0.12 * this.shape.diagonal), -1.5);
      this.partShadow.scale.set(2.5 * s * Math.hypot(a, c), 0.55 * s * Math.hypot(a, c), 1);
      this.turnable.updateMatrixWorld();
    } else this.turnable.visible = this.partShadow.visible = false;

    if (this.result && this.mode === 'result') {
      const reveal = this.coloured.userData.uReveal;
      reveal.value = calm ? 1.1 : Math.min(1.1, reveal.value + dt * 1.4);
      if (this.stale) this.repose();
    }
    if (this.change && this.change.grown < 1) {
      this.change.grown = calm ? 1 : Math.min(1, this.change.grown + dt / 0.25);
      for (const { m, full } of this.change.looks) m.opacity = full * this.change.grown;
    }
    for (const { group, home, node } of this.pushes) { // the arrow goes with the face it pushes
      group.position.copy(home);
      if (this.result && node >= 0) group.position.add(this.moved.fromArray(this.result.u, node));
    }
    this.arrowGroup.visible = !picking;
    this.aimed?.advance(this.aiming, ease(16));
    this.placed = true;
    this.label();
    if (picking) this.tellSign(unit);
    this.renderer.render(this.scene, this.camera);
  }

  /** the lowest and the highest place of the part and of the ball, wherever that is turned */
  private span(): [number, number] {
    const b = this.shape!.half[1], y = this.live!.at.y, far = this.aimed!.reach + 0.05 * this.shape!.diagonal;
    return [Math.min(-b, y - far), Math.max(b, y + far)];
  }
  /** as large as the part can be and still turn freely about its upright axis */
  private fill(w: number, h: number): number {
    const [a, b, c] = this.shape!.half, r = Math.hypot(a, c), k = ROUND / this.shape!.diagonal, tilt = FRONT.tilt;
    const wide = 2 * r * k, high = 2 * (b * Math.cos(tilt) + r * Math.sin(tilt)) * k;
    if (this.live && this.aimed) {
      const [low, top] = this.span(), { at } = this.live, round = Math.max(r, Math.hypot(at.x, at.z) + this.aimed.reach + 0.05 * this.shape!.diagonal);
      return Math.min((w * 0.9) / (2 * round * k), (h * 0.8) / ((top - low + 0.5 * r * Math.sin(tilt)) * k));
    }
    if (this.marks.changed && this.width < 1000) return Math.min(w / wide, (h * 0.9) / high);
    return Math.min((w * 0.86) / wide, (h * 0.66) / high);
  }

  private world(at: THREE.Vector3): THREE.Vector3 { return this.turnable.localToWorld(at.clone()); }
  /** in pixels of the canvas, which fills the page unless it is sliding in or out */
  private project(world: THREE.Vector3): { x: number; y: number } {
    const p = world.project(this.camera);
    return { x: ((p.x + 1) / 2) * this.width, y: ((1 - p.y) / 2) * this.height };
  }
  /** The part stands before this place of it. */
  private hidden(at: THREE.Vector3): boolean {
    const body = this.mode === 'result' && this.result ? this.result.mesh : this.plain;
    if (!body) return false;
    const w = this.world(at), d = w.sub(this.camera.position), far = d.length();
    this.ray.set(this.camera.position, d.normalize());
    this.ray.far = far - 0.03 * this.turnable.scale.x * (this.shape?.diagonal ?? 1);
    return this.ray.intersectObject(body, false).length > 0;
  }

  /** The label of the live load stands outside of its ball, or beside it where there is no room. */
  private besideBall(area: DOMRect): { x: number; y: number } {
    const q = this.ball()!, l = Math.hypot(q.x - q.cx, q.y - q.cy), size = AimArrow.BALL * q.r, grow = Math.max(1, 13 / size), ball = 1.15 * size * grow + 6;
    this.aimed!.grow(grow);
    const [ux, uy] = l > 0.25 * q.r ? [(q.x - q.cx) / l, (q.y - q.cy) / l] : [0, -1];
    const out = ball + Math.min(42 / Math.max(Math.abs(ux), 1e-3), 16 / Math.max(Math.abs(uy), 1e-3)), y = q.y + uy * out;
    if (y > area.bottom - 58 || y < area.top + 18) return { x: q.x + (q.x + ball + 80 < area.right ? 1 : -1) * (ball + 42), y: q.y };
    return { x: q.x + ux * out, y };
  }
  private label(): void {
    const area = this.area?.getBoundingClientRect(), n = this.tags.length;
    if (n) { // one of them looks for a visible place per frame: rays through a large part take their time
      const tag = this.tags[this.turnTag = (this.turnTag + 1) % n];
      if (tag.line) tag.now = tag.at.find((p) => !this.hidden(p)) ?? null;
    }
    const { pin } = this;
    if (pin && this.result) {
      const at = this.peak()!;
      pin.now = this.hidden(at) ? null : at;
      const text = this.live ? this.live.pin : this.words(this.result.v[this.result.top] * this.result.scene.max[this.kind], this.kind);
      if (pin.el.textContent !== text) pin.el.textContent = text;
    }
    const taken: [number, number][] = [];
    for (const tag of pin ? [...this.tags, pin] : this.tags) {
      const wanted = !!tag.now && !!area && (tag !== pin || (!this.crackTag && this.amount > 0.02 && !(this.width < 1000 && this.marks.changed?.length)));
      const at = wanted && tag.push ? tag.now!.clone().add(tag.push.group.position).sub(tag.push.home) : tag.now;
      const p = !wanted ? null : tag === this.liveTag && this.aimed ? this.besideBall(area!) : this.project(this.world(at!)), y0 = p ? p.y - (tag.line ? 42 : 0) : 0;
      let y = y0;
      if (p && (tag === pin || tag.el.classList.contains('chg'))) while (y > y0 - 120 && taken.some(([a, b]) => Math.abs(a - p.x) < 78 && Math.abs(b - y) < 28)) y -= 4; // over a label that is in its way
      if (p && tag.el.classList.contains('chg') && p.y > area!.top + 4) y = Math.max(y, area!.top + 18); // on a part that reaches the top, nearer to its place
      const seen = !!p && y > area!.top + 4 && p.y < area!.bottom - 4 && p.x > area!.left && p.x < area!.right;
      tag.el.style.display = seen ? '' : 'none';
      if (tag.line) tag.line.style.display = seen ? '' : 'none';
      if (!seen) continue;
      taken.push([p!.x, y]);
      if (tag.line) tag.line.style.height = `${Math.max(0, 30 + y0 - y)}px`;
      tag.el.style.transform = `translate(${p!.x.toFixed(1)}px, ${y.toFixed(1)}px) translate(-50%, -50%)`;
      if (tag.line) tag.line.style.transform = `translate(${(p!.x - 1).toFixed(1)}px, ${(p!.y - 30 - y0 + y).toFixed(1)}px)`;
    }
  }

  private tellSign(unit: number): void {
    const s = this.signSize * unit, w = SIGN.width * s, h = SIGN.height * s;
    const box = { left: (this.width - w) / 2, top: (this.height / 2 - ((1 - (this.width < 1000 ? 0.4 : 0.44) * 2) * HALF) * unit) - h / 2, width: w, height: h };
    const now = Object.values(box).map(Math.round).join();
    if (now === this.box) return;
    this.box = now;
    this.onsign(box);
  }
}

let map: THREE.CanvasTexture | null = null;
function shadowMap(): THREE.CanvasTexture {
  if (map) return map;
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const g = c.getContext('2d')!, spot = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  for (let i = 0; i <= 12; i++) spot.addColorStop(i / 12, `rgba(0,0,0,${(0.7 * (1 - i / 12) ** 1.7).toFixed(3)})`);
  g.fillStyle = spot;
  g.fillRect(0, 0, 128, 128);
  return (map = new THREE.CanvasTexture(c));
}
function shadow(): THREE.Mesh<THREE.PlaneGeometry, THREE.MeshBasicMaterial> {
  return new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: shadowMap(), transparent: true, depthWrite: false }));
}

/** Metal whose points carry a colour: `tint` = rgb and how much of it */
function tinted(): THREE.MeshStandardMaterial {
  const m = new THREE.MeshStandardMaterial({ color: 0xdde3e2, metalness: 1, roughness: 0.27 });
  m.onBeforeCompile = (s) => {
    s.vertexShader = `attribute vec4 tint; varying vec4 vTint;\n${s.vertexShader}`.replace('#include <begin_vertex>', '#include <begin_vertex>\nvTint = tint;');
    s.fragmentShader = `varying vec4 vTint;\n${s.fragmentShader}`.replace('#include <metalnessmap_fragment>', `#include <metalnessmap_fragment>
diffuseColor.rgb = mix(diffuseColor.rgb, vTint.rgb * .6, vTint.a);
totalEmissiveRadiance += vTint.rgb * .42 * vTint.a;
metalnessFactor = mix(metalnessFactor, 0., vTint.a);
roughnessFactor = mix(roughnessFactor, .42, vTint.a);`);
  };
  m.customProgramCacheKey = () => 'simlink-part';
  return m;
}
