/** What the stage does without drawing: no WebGL here, every method still works. */
import { beforeEach, afterEach, describe, expect, it, vi } from 'vitest';
import { dragOn } from './drag';
import type { Scene3D } from './result';
import { Stage } from './stage';

const context = new Proxy({}, { get: () => () => ({ addColorStop() {} }), set: () => true });
beforeEach(() => {
  vi.stubGlobal('matchMedia', () => ({ matches: false }));
  vi.stubGlobal('document', { createElement: () => ({ getContext: () => context }) });
});
afterEach(() => vi.unstubAllGlobals());

const PLATE = { d: 10, W: 50, t: 5, L: 200 };
function stage(): Stage {
  const s = new Stage({ getContext: () => null } as unknown as HTMLCanvasElement);
  s.setSpecimens([{ key: 'plate', params: PLATE }]);
  s.select('plate', 'result');
  return s;
}

describe('zoom', () => {
  it('says so when it could not go as far as asked', () => {
    const s = stage(), told: number[] = [];
    s.onZoom((z) => told.push(z));
    s.setZoom(9);
    s.setZoom(9); // already at the end: the caller still has the wrong number
    s.setZoom(3);
    expect(told).toEqual([3, 3]);
  });
});

describe('cut', () => {
  const scene = (shape: Scene3D['shape']): Scene3D => ({
    shape, thickness: 5, points: new Float32Array([0, 0, 0, 4, 0, 0, 4, 10, 0]), tris: new Uint32Array([0, 1, 2]),
    edges: new Uint32Array([0, 1, 1, 2, 2, 0]), kinds: [], max: {}, exaggeration: 1,
    frames: [{ i: 0, u: new Float32Array(9), values: {} }],
  });
  const body = (s: Stage) => (s as unknown as { shown: { body: unknown } }).shown.body;
  it.each([['plane', true], ['revolve', false]] as const)('a %s body is kept: %s', (shape, kept) => {
    const s = stage();
    s.setResult(scene(shape), 'vonmises');
    const before = body(s);
    s.setCut(true);
    expect(body(s) === before).toBe(kept);
  });
});

describe('the colours of the case before', () => {
  const scene = (): Scene3D => ({
    shape: 'plane', thickness: 5, points: new Float32Array([0, 0, 0, 4, 0, 0, 4, 10, 0]), tris: new Uint32Array([0, 1, 2]),
    edges: new Uint32Array([0, 1, 1, 2, 2, 0]), kinds: [], max: {}, exaggeration: 1, frames: [{ i: 0, u: new Float32Array(9), values: {} }],
  });
  const coloured = () => {
    const s = stage(), inside = s as unknown as { shown: { slot: { motion: { reveal: number } } } | null };
    s.setResult(scene(), 'vonmises');
    inside.shown!.slot.motion.reveal = 1;
    return { s, inside };
  };
  it('are gone at once while the next result is on its way', () => {
    const { s, inside } = coloured();
    s.setResult(null, 'vonmises');
    expect(inside.shown).toBeNull();
  });
  it('fade when the result screen is left', () => {
    const { s, inside } = coloured();
    s.select('plate', 'sizes');
    s.setResult(null, 'vonmises');
    expect(inside.shown).not.toBeNull();
  });
});

describe('dragOn', () => {
  function wheel(used: boolean) {
    const el = Object.assign(new EventTarget(), { style: { touchAction: 'pan-y' } });
    const off = dragOn(el as unknown as HTMLElement, { hold() {}, move() {}, zoomBy: () => used });
    const e = Object.assign(new Event('wheel', { cancelable: true }), { deltaY: 10 });
    el.dispatchEvent(e);
    return { el, off, stopped: e.defaultPrevented };
  }
  it('lets the page scroll when the wheel does not zoom', () => {
    expect(wheel(true).stopped).toBe(true);
    expect(wheel(false).stopped).toBe(false);
  });
  it('keeps touch for itself while attached', () => {
    const { el, off } = wheel(true);
    expect(el.style.touchAction).toBe('none');
    off();
    expect(el.style.touchAction).toBe('pan-y');
  });
});
