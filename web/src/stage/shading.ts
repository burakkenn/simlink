/** Metal that can carry a result in 9 flat colour bands, the room it reflects, the soft shadow, the theme's colours. */
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

/** the colour scale, low to high; the legend uses the same nine */
export const BANDS = ['#1f3fa8', '#1f78d1', '#1fb0d8', '#2cc9a0', '#8bd646', '#f0e13a', '#fbb02a', '#f4702a', '#d42a2a'];

const bands = { value: BANDS.map((c) => new THREE.Color(c)) };

export interface Metal extends THREE.MeshStandardMaterial {
  /** uReveal: how far from the middle the colours reach; uFade: 0 clear … 1 background */
  userData: { uReveal: { value: number }; uFade: { value: number } };
}

/** `ground`: the page's background as sRGB 0..1, shared by all specimens. */
export function metal(ground: { value: THREE.Vector3 }): Metal {
  const m = new THREE.MeshStandardMaterial({ color: 0xdde3e2, metalness: 1, roughness: 0.27 }) as Metal;
  m.userData = { uReveal: { value: 0 }, uFade: { value: 0 } };
  m.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, m.userData, { uGround: ground, uBands: bands });
    s.vertexShader = `attribute float value; attribute float along; attribute float axis;
varying float vValue; varying float vAlong; varying float vAxis;\n${s.vertexShader}`
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvValue = value; vAlong = along; vAxis = axis;');
    s.fragmentShader = `uniform float uReveal, uFade; uniform vec3 uGround; uniform vec3 uBands[9];
varying float vValue; varying float vAlong; varying float vAxis;\n${s.fragmentShader}`
      .replace('#include <metalnessmap_fragment>', `#include <metalnessmap_fragment>
float on = 1. - smoothstep(uReveal - .085, uReveal, vAlong);
vec3 band = uBands[int(clamp(vValue * 9., 0., 8.))];
if (vAxis < fwidth(vAxis)) band *= .3; // a pixel-wide line parts the two faces of a cut
diffuseColor.rgb = mix(diffuseColor.rgb, band * .42, on);
totalEmissiveRadiance += band * .52 * on;
metalnessFactor = mix(metalnessFactor, 0., on);
roughnessFactor = mix(roughnessFactor, .42, on);`)
      .replace('#include <dithering_fragment>', '#include <dithering_fragment>\ngl_FragColor.rgb = mix(gl_FragColor.rgb, uGround, uFade);');
  };
  m.customProgramCacheKey = () => 'simlink-metal';
  return m;
}

/** Room reflections and one sun; returns the texture to dispose. */
export function light(scene: THREE.Scene, renderer: THREE.WebGLRenderer): THREE.WebGLRenderTarget {
  const pmrem = new THREE.PMREMGenerator(renderer), room = new RoomEnvironment();
  const target = pmrem.fromScene(room, 0.03);
  room.dispose();
  pmrem.dispose();
  scene.environment = target.texture;
  scene.environmentIntensity = 0.85;
  const sun = new THREE.DirectionalLight(0xffffff, 1.6);
  sun.position.set(-3, 4, 6);
  scene.add(sun);
  return target;
}

export function shadowTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const g = c.getContext('2d')!, spot = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  spot.addColorStop(0, 'rgba(255,255,255,1)');
  spot.addColorStop(0.45, 'rgba(255,255,255,.42)');
  spot.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = spot;
  g.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(c);
}

/** Reads `--bg` (what faded specimens sink into) and `--ink`; the shadow is a deep tone of the darker of the two. */
export function readTheme(el: Element, ground: THREE.Vector3, shadow: THREE.Color): void {
  const css = getComputedStyle(el);
  const read = (name: string, or: string) => new THREE.Color().setStyle(css.getPropertyValue(name).trim() || or);
  const bg = read('--bg', '#bfe3d7'), ink = read('--ink', '#0c2b26');
  const { r, g, b } = bg.getRGB({ r: 0, g: 0, b: 0 } as THREE.RGB, THREE.SRGBColorSpace);
  ground.set(r, g, b);
  const sum = (c: THREE.Color) => c.r + c.g + c.b;
  shadow.copy(sum(bg) < sum(ink) ? bg : ink).multiplyScalar(0.25);
}
