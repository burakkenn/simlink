<script lang="ts">
  /** The outline of a specimen: with its sizes at its real proportions, for where there is no 3D;
   *  without them a small sign that tells the four apart (Geçmiş). */
  import type { TemplateKey } from '../lib/api';
  import { flatShape, plateShape, profile, type Params } from '../stage/shapes';

  let { key, params }: { key: TemplateKey | 'part'; params?: Params } = $props();

  /** in a box of 32 x 84: the flat one is wider than the round one, the notched one has its neck in the middle */
  const SIGN: Record<TemplateKey | 'part', string> = {
    part: 'M0 22H20V34H32V62H0ZM23 22L32 31H23Z',
    plate: 'M5 0H27V84H5ZM16 35.5A6.5 6.5 0 1 0 16 48.5A6.5 6.5 0 1 0 16 35.5Z',
    tensile: 'M3.5 0H28.5V17Q21 21 21 31V53Q21 63 28.5 67V84H3.5V67Q11 63 11 53V31Q11 21 3.5 17Z',
    flat: 'M0 0H32V17Q23.5 21 23.5 31V53Q23.5 63 32 67V84H0V67Q8.5 63 8.5 53V31Q8.5 21 0 17Z',
    notched: 'M3.5 0H28.5V15Q25 17 25 22V35.5A6.5 6.5 0 0 0 25 48.5V62Q25 67 28.5 69V84H3.5V69Q7 67 7 62V48.5A6.5 6.5 0 0 0 7 35.5V22Q7 17 3.5 15Z',
  };

  const rings = $derived.by((): [number, number][][] => {
    if (!params || key === 'part') return [];
    if (key === 'plate' || key === 'flat') {
      const { outline, holes } = key === 'plate' ? plateShape(params) : flatShape(params);
      return [outline, ...holes];
    }
    const { y, r } = profile(key, params);
    const side = y.map((v, i): [number, number] => [r[i], v]);
    return [[...side, ...side.map(([x, v]): [number, number] => [-x, v]).reverse()]];
  });
  const half = $derived((rings[0] ?? []).reduce(([x, y], p) => [Math.max(x, p[0]), Math.max(y, p[1])], [0, 0]));
  const d = $derived(!params ? SIGN[key] : rings.map((ring) => `M${ring.map((p) => p.join(' ')).join('L')}Z`).join(''));
</script>

<svg viewBox={!params ? '0 0 32 84' : `${-half[0]} ${-half[1]} ${2 * half[0]} ${2 * half[1]}`} aria-hidden="true"><path {d} fill="currentColor" fill-rule="evenodd" /></svg>

<style>
  svg { display: block; width: 100%; height: 100%; }
</style>
