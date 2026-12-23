/** "Kendi parçan": a metal sheet with STEP raised on it in dark letters, one corner bent forward. 1.84 wide, 2.48 high. */
import * as THREE from 'three';
import { LETTERS } from './letters';

export const SIGN = { width: 1.84, height: 2.48 };

export function stepSign(): THREE.Group {
  const sheet = new THREE.Group(), w = SIGN.width / 2, h = SIGN.height / 2, c = 0.5, k = 0.09, q = new THREE.Shape();
  const add = (g: THREE.BufferGeometry, m: THREE.Material, to: THREE.Object3D = sheet) => { const o = new THREE.Mesh(g, m); to.add(o); return o; };
  q.moveTo(-w + k, -h); q.lineTo(w - k, -h); q.quadraticCurveTo(w, -h, w, -h + k); q.lineTo(w, h - c); q.lineTo(w - c, h);
  q.lineTo(-w + k, h); q.quadraticCurveTo(-w, h, -w, h - k); q.lineTo(-w, -h + k); q.quadraticCurveTo(-w, -h, -w + k, -h);
  const thick = { depth: 0.045, bevelEnabled: true, bevelSize: 0.01, bevelThickness: 0.01, bevelSegments: 2, curveSegments: 10 };
  const flat = (s: THREE.Shape) => new THREE.ExtrudeGeometry(s, thick).translate(0, 0, -0.0225);
  add(flat(q), new THREE.MeshStandardMaterial({ color: 0xdde3e2, metalness: 1, roughness: 0.27 }));

  const line = (l: [number, number][]) => l.map(([x, y]) => new THREE.Vector2(x, y));
  const word = LETTERS.map(([outer, ...holes]) => {
    const s = new THREE.Shape(line(outer));
    s.holes = holes.map((o) => new THREE.Path(line(o)));
    return s;
  });
  // their soft shadow on the sheet: twelve faint copies, each a little to the side
  const under = new THREE.ShapeGeometry(word), faint = new THREE.MeshBasicMaterial({ color: 0x0c2b26, transparent: true, opacity: 0.05, depthWrite: false });
  for (let i = 0; i < 12; i++) {
    const a = (i / 12) * 2 * Math.PI, r = (0.022 * ((i % 3) + 1)) / 3;
    add(under, faint).position.set(0.022 + r * Math.cos(a), -0.026 + r * Math.sin(a), 0.0345 + i * 0.0001);
  }
  add(new THREE.ExtrudeGeometry(word, { depth: 0.05, bevelEnabled: true, bevelSize: 0.011, bevelOffset: -0.011, bevelThickness: 0.022, bevelSegments: 5 }),
    new THREE.MeshStandardMaterial({ color: 0x0c2b26, metalness: 0.1, roughness: 0.32 })).position.set(0.015, 0, 0.0325);

  const dull = new THREE.MeshStandardMaterial({ color: 0x5f6f69, metalness: 0.35, roughness: 0.5 });
  const corner = new THREE.Shape(), n = c / Math.SQRT2, hinge = new THREE.Group();
  corner.moveTo(-n, 0); corner.lineTo(n, 0); corner.lineTo(0, n);
  add(new THREE.CylinderGeometry(0.045, 0.045, c * Math.SQRT2 - 0.03, 20), dull, hinge).rotation.z = Math.PI / 2;
  add(flat(corner), dull, hinge).rotation.x = THREE.MathUtils.degToRad(142);
  hinge.rotation.z = -Math.PI / 4;
  hinge.position.set(w - c / 2, h - c / 2, 0.03);
  sheet.add(hinge);
  return sheet;
}
