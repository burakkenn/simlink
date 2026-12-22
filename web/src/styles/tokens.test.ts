import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

const read = (name: string) => readFileSync(new URL(name, import.meta.url), 'utf8');
const css = read('./tokens.css');
const base = read('./base.css');

type Tokens = Record<string, string>;
const block = (selector: string): Tokens => {
  const start = css.indexOf(`${selector} {`);
  const body = css.slice(start, css.indexOf('\n}', start));
  return Object.fromEntries([...body.matchAll(/(--[\w-]+):\s*([^;]+);/g)].map((m) => [m[1], m[2].trim()]));
};
const light = block(':root');
const themes: [string, Tokens][] = [['light', light], ['dark', { ...light, ...block("[data-theme='dark']") }]];

const channels = (tokens: Tokens, name: string) => {
  const hex = tokens[name];
  expect(hex, name).toMatch(/^#[0-9a-f]{6}$/);
  return [1, 3, 5].map((i) => {
    const v = parseInt(hex.slice(i, i + 2), 16) / 255;
    return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  });
};
/** WCAG contrast ratio of two tokens */
const contrast = (tokens: Tokens, a: string, b: string) => {
  const [hi, lo] = [a, b].map((n) => channels(tokens, n)).map(([r, g, bl]) => 0.2126 * r + 0.7152 * g + 0.0722 * bl).sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
};
/** OKLab distance x 100: how different two colours look */
const distance = (tokens: Tokens, a: string, b: string) => {
  const [p, q] = [a, b].map((n) => {
    const [r, g, bl] = channels(tokens, n);
    const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * bl);
    const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * bl);
    const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * bl);
    return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
      0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s];
  });
  return 100 * Math.hypot(...p.map((v, i) => v - q[i]));
};

// ANSYS cases of a sweep (the first is --series-1), then the test curves and the crack mark drawn on the same chart
const CASES = ['--series-1', '--case-2', '--case-3', '--case-4', '--case-5', '--case-6'];
const CHART = [...CASES, '--series-2', '--series-3', '--crack'];

describe.each(themes)('%s theme', (_, tokens) => {
  it.each([...CHART, '--muted'])('%s is at least 3:1 on the card', (name) => {
    expect(contrast(tokens, name, '--card')).toBeGreaterThanOrEqual(3);
  });

  // the curves of Malzeme stand on the ground, without a card; the thin lines of the other specimens are --muted at 75 %
  it.each(['--series-1', '--series-2', '--series-3', '--muted', '--ink'])('%s is at least 3:1 on the ground', (name) => {
    expect(contrast(tokens, name, '--bg')).toBeGreaterThanOrEqual(3);
  });
  it('texts of Malzeme are at least 4.5:1 on the ground', () => {
    for (const name of ['--ink', '--muted', '--bad', '--warn']) expect(contrast(tokens, name, '--bg'), name).toBeGreaterThanOrEqual(4.5);
  });

  it('every pair of chart colours can be told apart', () => {
    const close = CHART.flatMap((a, i) => CHART.slice(0, i).map((b) => [a, b, distance(tokens, a, b)] as const)).filter((p) => p[2] < 11);
    expect(close).toEqual([]);
  });

  it('the focus ring is at least 3:1 on the ground, the card and the field', () => {
    const ring = base.match(/:focus-visible \{ outline: 3px solid var\((--[\w-]+)\)/)?.[1] ?? '';
    for (const under of ['--bg', '--card', '--field']) expect(contrast(tokens, ring, under)).toBeGreaterThanOrEqual(3);
  });

  it.each(['--ink', '--muted', '--bad', '--warn'])('%s text is at least 4.5:1 on the ground of the sizes', (name) => {
    expect(contrast(tokens, name, '--bg')).toBeGreaterThanOrEqual(4.5);
  });
});
