<script lang="ts">
  /** 1000 of the opened part; those that yield turn red and fall over. */
  import * as THREE from 'three';
  import { short } from '../lib/format';
  import { t } from '../lib/i18n.svelte';
  import { many, PARTS, whole } from './many.svelte';
  import { coarser } from './spread';
  import { part } from './store.svelte';
  /** triangles of one part in the field; the one that is picked has all of its own */
  const DX = 0.8, DZ = 0.78, MOST = 4000;
  let box = $state<HTMLElement>(), canvas = $state<HTMLCanvasElement>();
  let flat = $state(false), turn: (() => void) | null = null;
  let draw: (() => void) | null = null, tip = $state<{ x: number; y: number } | null>(null);
  $effect(() => {
    if (!box || !canvas || !part.shape) return;
    const el = box, { position, index, diagonal, half } = part.shape;
    let R: THREE.WebGLRenderer;
    try { R = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true }); } catch { flat = true; return; }
    R.setPixelRatio(Math.min(2, devicePixelRatio));
    const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(26, 1, 0.1, 500), all = new THREE.Group();
    const solid = (p: ArrayLike<number>, i: ArrayLike<number>) => {
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(Float32Array.from(p), 3)); g.setIndex(new THREE.BufferAttribute(Uint32Array.from(i), 1)); g.scale(1 / diagonal, 1 / diagonal, 1 / diagonal); g.computeVertexNormals();
      return g;
    };
    const few = index.length > 3 * MOST ? coarser(position, index, MOST) : null, own = solid(position, index), g = few ? solid(few.position, few.index) : own;
    const mesh = new THREE.InstancedMesh(g, new THREE.MeshStandardMaterial({ roughness: 0.55, metalness: 0.25, flatShading: !!few }), PARTS), near = new THREE.Mesh(own, new THREE.MeshStandardMaterial({ roughness: 0.55, metalness: 0.25 }));
    mesh.frustumCulled = false; all.add(mesh, near); scene.add(all, new THREE.HemisphereLight('#ffffff', '#3a5a52', 1.7)); const sun = new THREE.DirectionalLight('#ffffff', 2.2); sun.position.set(-4, 9, 6); scene.add(sun);
    const fall = new Float32Array(PARTS).fill(-1), at: [number, number][] = [], m = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), p = new THREE.Vector3(), one = new THREE.Vector3(1, 1, 1), c = new THREE.Color(), fine = new THREE.Color(), bad = new THREE.Color(), lit = new THREE.Color('#ffffff');
    const low = half[1] / diagonal, still = matchMedia('(prefers-reduced-motion: reduce)'); let frame = 0, cols = 40;
    const tones = () => { const s = getComputedStyle(el); fine.set(s.getPropertyValue('--fine').trim()); bad.set(s.getPropertyValue('--bent').trim()); };
    tones();
    const theme = new MutationObserver(() => { tones(); draw?.(); }); theme.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    const place = () => {
      const w = el.clientWidth, h = el.clientHeight; if (!w || !h) return;
      R.setSize(w, h, false); cam.aspect = w / h; cols = w > h * 1.05 ? 40 : 25; const rows = PARTS / cols;
      for (let i = 0; i < PARTS; i++) at[i] = [((i % cols) - (cols - 1) / 2) * DX, (Math.floor(i / cols) - (rows - 1) / 2) * DZ];
      const dir = new THREE.Vector3(0, 0.95, 1).normalize(), corner = new THREE.Vector3(); let far = 5;
      all.rotation.y = many.yaw; all.updateMatrixWorld(); // the whole field in sight, whichever way it is turned
      for (; far < 200; far += 0.25) {
        cam.position.copy(dir).multiplyScalar(far); cam.lookAt(0, 0, 0); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
        if ([[-1, -1], [1, -1], [-1, 1], [1, 1]].every(([x, z]) => { corner.set((x * cols * DX) / 2, 0, (z * rows * DZ) / 2).applyMatrix4(all.matrixWorld).project(cam); return Math.abs(corner.x) < 0.98 && corner.y < 0.88 && corner.y > -0.9; })) break;
      }
    };
    const step = () => {
      frame = 0; let on = false; if (!at.length) return;
      for (let i = 0; i < PARTS; i++) {
        const goal = many.bends(i) ? 1 : 0;
        if (fall[i] < 0 || still.matches) fall[i] = goal; else if (fall[i] !== goal) { fall[i] += (goal - fall[i]) * 0.2; if (Math.abs(goal - fall[i]) < 0.01) fall[i] = goal; else on = true; }
        const f = fall[i], mine = many.picked === i, big = mine ? 5 : 1 + 0.45 * f;
        q.setFromEuler(e.set(0, 0, mine ? 0 : -1.45 * f)); m.compose(p.set(at[i][0], mine ? 3.2 : (low + (0.2 - low) * f) * big, at[i][1]), q, one.setScalar(big));
        if (mine) { near.position.copy(p); near.quaternion.copy(q); near.scale.setScalar(big); near.material.color.copy(fine).lerp(bad, f).lerp(lit, 0.15); m.makeScale(0, 0, 0); }
        mesh.setMatrixAt(i, m);
        mesh.setColorAt(i, c.copy(fine).lerp(bad, f)); 
      }
      mesh.instanceMatrix.needsUpdate = true; mesh.instanceColor!.needsUpdate = true; near.visible = many.picked !== null; all.rotation.y = many.yaw; all.updateMatrixWorld();
      R.render(scene, cam);
      if (many.picked === null) tip = null; else { p.set(at[many.picked][0], 3.4, at[many.picked][1]).applyMatrix4(all.matrixWorld); const w = el.clientWidth, h = el.clientHeight, edge = p.clone().setX(p.x + 2.1).project(cam).x; p.project(cam);
        const x = ((p.x + 1) / 2) * w, y = ((1 - p.y) / 2) * h, half = ((edge - p.x) / 2) * w; // beside the part, on the side with more room
        tip = { x: Math.min(w - 120, Math.max(120, x + (x < w / 2 ? 1 : -1) * (half + 122))), y: Math.min(h - 8, Math.max(108, y + 50)) };
        if (w < 700) tip = { x: Math.min(w - 120, Math.max(120, x)), y: y + 1.5 * half + 112 < h ? y + 1.5 * half + 112 : y - 1.5 * half - 6 }; }
      if (on) draw!();
    };
    draw = () => { frame ||= requestAnimationFrame(step); };
    const ro = new ResizeObserver(() => { place(); draw!(); }); turn = () => { place(); draw!(); }; ro.observe(el);
    let from: { x: number; yaw: number; far: number } | null = null;
    const down = (ev: PointerEvent) => { from = { x: ev.clientX, yaw: many.yaw, far: 0 }; el.setPointerCapture(ev.pointerId); };
    const move = (ev: PointerEvent) => { if (!from) return; const d = ev.clientX - from.x; from.far = Math.max(from.far, Math.abs(d)); if (from.far > 5) many.yaw = from.yaw + d * 0.006; };
    const up = (ev: PointerEvent) => {
      if (from && from.far <= 5 && ev.type === 'pointerup') {
        const r = el.getBoundingClientRect(), ray = new THREE.Raycaster(); ray.setFromCamera(new THREE.Vector2(((ev.clientX - r.left) / r.width) * 2 - 1, 1 - ((ev.clientY - r.top) / r.height) * 2), cam);
        const hit = ray.ray.intersectPlane(new THREE.Plane(new THREE.Vector3(0, 1, 0), -0.25), new THREE.Vector3());
        if (hit) { all.worldToLocal(hit); let best = -1, near = 1; at.forEach(([x, z], i) => { const l = Math.hypot(x - hit.x, z - hit.z); if (l < near) { near = l; best = i; } }); many.picked = best < 0 || best === many.picked ? null : best; }
      }
      from = null;
    };
    el.addEventListener('pointerdown', down); el.addEventListener('pointermove', move); el.addEventListener('pointerup', up); el.addEventListener('pointercancel', up);
    return () => { cancelAnimationFrame(frame); ro.disconnect(); theme.disconnect(); draw = turn = null; mesh.dispose(); mesh.material.dispose(); near.material.dispose(); g.dispose(); own.dispose(); R.dispose(); el.removeEventListener('pointerdown', down); el.removeEventListener('pointermove', move); el.removeEventListener('pointerup', up); el.removeEventListener('pointercancel', up); };
  });
  $effect(() => { void many.limits; void many.load; void many.picked; draw?.(); });
  $effect(() => { void many.yaw; turn?.(); });
  function onkeydown(e: KeyboardEvent) { if ((e.key === 'ArrowLeft' || e.key === 'ArrowRight') && !e.ctrlKey && !e.altKey && !e.metaKey) many.yaw += e.key === 'ArrowLeft' ? -0.1 : 0.1; }
  const q = $derived(many.picked === null ? null : many.about(many.picked));
</script>

<!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
<div class="crowd" bind:this={box} tabindex="0" role="group" {onkeydown} aria-label={t('1000 parça yan yana, {n} tanesi kalıcı eğildi. Sürükle ya da sol ve sağ okla çevir, bir parçaya dokun.', { n: whole(many.bent) })}>
  <canvas bind:this={canvas} class:gone={flat} aria-hidden="true"></canvas>
  {#if flat}<p class="flat">{t('3D görüntü bu ekranda çizilemiyor. Sayılar yine doğru.')}</p>{/if}
  <p class="key"><i class="a"></i> {t('sağlam')} <i class="b"></i> {t('kalıcı eğildi')} <span>{t('Bir parçaya dokun, farkını gör.')}</span></p>
  {#if q && tip}<div class="tip" role="status" style:left={`${tip.x}px`} style:top={`${tip.y}px`}><b class:bad={many.bends(many.picked!)}>{t(many.bends(many.picked!) ? '{n}. parça eğildi' : '{n}. parça sağlam', { n: many.picked! + 1 })}</b>{t('Gelen yük {v}', { v: many.text(q.load) })}<br />{#if q.size}{q.size}<br />{/if}{t('Gerilme {s}, dayanımı {y} MPa', { s: short(q.s), y: short(q.y) })}</div>{/if}
</div>

<style>
  .crowd { --fine: #c3cfd4; --bent: #ff4b3a; cursor: grab; outline-offset: -6px; position: absolute; z-index: 1; inset: 0; background: var(--bg); touch-action: pan-y; }
  canvas { width: 100%; height: 100%; display: block; }
  .key { position: absolute; left: calc(var(--edge) - 2px); bottom: 18px; margin: 0; font-size: 14px; font-weight: 700; color: var(--ink); }
  .key i { display: inline-block; width: 11px; height: 11px; border-radius: 50%; margin: 0 3px 0 8px; } .key i:first-child { margin-left: 0; }
  .a { background: var(--fine); } .b { background: var(--bent); }
  :global([data-theme='light']) .crowd { --fine: #5f747c; --bent: #c8281a; }
  .crowd:active { cursor: grabbing; } .gone { visibility: hidden; }
  .flat { position: absolute; inset: 30vh 0 auto; margin: 0 auto; max-width: 24em; padding: 0 16px; font-size: 16px; color: var(--muted); text-align: center; } .key span { margin-left: 12px; font-weight: 500; color: var(--muted); }
  .tip { position: absolute; width: 232px; transform: translate(-50%, -100%); padding: 9px 12px; border-radius: 11px; background: var(--ink); color: var(--bg); font-size: 13.5px; line-height: 1.45; pointer-events: none; font-variant-numeric: tabular-nums; }
  .tip b { display: block; font-size: 15px; } .tip .bad { color: #b3261a; } :global([data-theme='light']) .tip .bad { color: #ff9c8f; }
  @media (max-width: 999px) { .key { left: 16px; bottom: 6px; font-size: 13px; } .key span { display: none; } }
</style>
