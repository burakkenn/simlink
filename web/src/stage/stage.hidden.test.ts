/** Nothing is drawn while nobody can see the stage. The renderer only counts its frames here. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const drawn = vi.hoisted(() => ({ n: 0 }));
vi.mock('three', async (orig) => ({ ...(await orig<typeof import('three')>()),
  WebGLRenderer: class { setPixelRatio() {} setSize() {} dispose() {} forceContextLoss() {} render() { drawn.n++; } } }));
vi.mock('./shading', async (orig) => ({ ...(await orig<typeof import('./shading')>()), light: () => ({ dispose() {} }), readTheme() {} }));

import { Stage } from './stage';

let doc: EventTarget & { hidden: boolean };
let frames: Map<number, (now: number) => void>;
let resized: () => void;
let id = 0;
const context = new Proxy({}, { get: () => () => ({ addColorStop() {} }), set: () => true });
/** the browser asks for `n` frames; returns how many were drawn */
const run = (n: number) => {
  const before = drawn.n;
  for (let i = 0; i < n; i++) {
    const now = [...frames.values()];
    frames.clear();
    now.forEach((f) => f(performance.now()));
  }
  return drawn.n - before;
};

beforeEach(() => {
  frames = new Map();
  doc = Object.assign(new EventTarget(), { hidden: false, documentElement: {}, createElement: () => ({ getContext: () => context }) });
  vi.stubGlobal('document', doc);
  vi.stubGlobal('devicePixelRatio', 1);
  vi.stubGlobal('matchMedia', () => Object.assign(new EventTarget(), { matches: false }));
  vi.stubGlobal('requestAnimationFrame', (f: () => void) => { frames.set(++id, f); return id; });
  vi.stubGlobal('cancelAnimationFrame', (i: number) => frames.delete(i));
  vi.stubGlobal('MutationObserver', class { observe() {} disconnect() {} });
  vi.stubGlobal('ResizeObserver', class { constructor(cb: () => void) { resized = cb; } observe() {} disconnect() {} });
});
afterEach(() => vi.unstubAllGlobals());

const canvas = () => Object.assign(new EventTarget(), { clientWidth: 800, clientHeight: 600, getContext: () => ({}) });

describe('nobody sees the stage', () => {
  it('a hidden window stops the drawing, and it goes on when the window is back', () => {
    const s = new Stage(canvas() as unknown as HTMLCanvasElement);
    expect(s.ok).toBe(true);
    expect(run(3)).toBe(3);
    doc.hidden = true;
    doc.dispatchEvent(new Event('visibilitychange'));
    expect([run(3), frames.size]).toEqual([0, 0]);
    doc.hidden = false;
    doc.dispatchEvent(new Event('visibilitychange'));
    expect(run(3)).toBe(3);
    s.destroy();
    expect(run(1)).toBe(0);
  });
  it('a hidden canvas (Malzeme is open) does the same', () => {
    const c = canvas(), s = new Stage(c as unknown as HTMLCanvasElement);
    c.clientWidth = c.clientHeight = 0; // display: none
    resized();
    expect([run(3), frames.size]).toEqual([0, 0]);
    c.clientWidth = 800; c.clientHeight = 600;
    resized();
    expect(run(3)).toBe(3);
    s.destroy();
  });
});
