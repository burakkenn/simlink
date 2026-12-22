import { Color, PlaneGeometry, Scene, Texture, Vector3 } from 'three';
import { describe, expect, it } from 'vitest';
import type { TemplateKey } from '../lib/api';
import { Specimen, type Common } from './specimen';

const common = { scene: new Scene(), ground: { value: new Vector3() }, shadowColor: new Color(),
  shadowMap: new Texture(), shadowPlane: new PlaneGeometry(1, 1) } as unknown as Common;
const SIZES: Record<TemplateKey, Record<string, number>> = {
  plate: { W: 50, L: 200, t: 5, d: 10 },
  tensile: { D: 12.5, L0: 50, Lc: 60, R: 10, Dg: 20, defect: 0.001 },
  flat: { W: 12.5, t: 3, L0: 50, Lc: 57, R: 12.5, Wg: 20, defect: 0.001 },
  notched: { D: 12.7, d: 6.35, r: 3.18, Le: 25.4, Lc: 76.2, R: 6.35, Dg: 25.4, pull: 1 },
};
const where = (s: Specimen) => {
  const { x, y, width, height } = s.screen(new Vector3(0, 0, 12), 1e5, 1280, 780);
  return [x, y, width, height];
};

describe('specimen', () => {
  it('sizes typed on the way leave no trace', () => {
    const s = new Specimen(common, 'notched', SIZES.notched, 0), fresh = where(s);
    for (const Lc of [7, 76, 250, 0, 76.2]) s.setParams({ ...SIZES.notched, Lc });
    expect(where(s)).toEqual(fresh);
  });

  it('every size may pass through 0', () => {
    for (const key of Object.keys(SIZES) as TemplateKey[]) {
      const s = new Specimen(common, key, SIZES[key], 0), fresh = where(s);
      for (const name of Object.keys(SIZES[key])) {
        s.setParams({ ...SIZES[key], [name]: 0 });
        expect(where(s).every(Number.isFinite), `${key} ${name}`).toBe(true);
        for (const a of Object.values(s.body.geometry.attributes)) {
          expect([...a.array].every(Number.isFinite), `${key} ${name}`).toBe(true);
        }
      }
      s.setParams(SIZES[key]);
      expect(where(s)).toEqual(fresh);
    }
  });

  it('a size that is no number keeps the last shape', () => {
    const s = new Specimen(common, 'notched', SIZES.notched, 0), fresh = where(s);
    expect(s.setParams({ ...SIZES.notched, D: NaN })).toBe(false);
    expect(where(s)).toEqual(fresh);
  });

  it('starts with a size that is no number: drawn without it, and the first real sizes put it right', () => {
    for (const key of Object.keys(SIZES) as TemplateKey[]) {
      for (const [name, bad] of [...Object.keys(SIZES[key]).map((n) => [n, NaN] as const), ['all', Infinity] as const]) {
        const s = new Specimen(common, key, name === 'all' ? Object.fromEntries(Object.keys(SIZES[key]).map((n) => [n, bad])) : { ...SIZES[key], [name]: bad }, 0);
        expect(where(s).every(Number.isFinite), `${key} ${name}`).toBe(true);
        expect([...s.body.geometry.attributes.position.array].every(Number.isFinite), `${key} ${name}`).toBe(true);
        expect(s.setParams(SIZES[key]), `${key} ${name}`).toBe(true);
        expect(where(s)[3], `${key} ${name}`).toBeGreaterThan(0);
      }
    }
  });

  it('a very wide one gets smaller instead of reaching under the panel', () => {
    const s = new Specimen(common, 'plate', SIZES.plate, 0), fresh = where(s);
    s.setParams({ ...SIZES.plate, W: 1000 });
    const eye = { x: 0, y: 0, z: 12 } as never;
    expect(s.screen(eye, 1200, 1000, 700).width).toBeLessThan(450); // about 100 px a unit
    s.setParams(SIZES.plate);
    expect(where(s)).toEqual(fresh);
  });
});
