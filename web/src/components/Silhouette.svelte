<script lang="ts">
  /** The outline of a specimen at its real proportions, for where there is no 3D. */
  import type { TemplateKey } from '../lib/api';
  import { flatShape, plateShape, profile, type Params } from '../stage/shapes';

  let { key, params }: { key: TemplateKey; params: Params } = $props();

  const rings = $derived.by((): [number, number][][] => {
    if (key === 'plate' || key === 'flat') {
      const { outline, holes } = key === 'plate' ? plateShape(params) : flatShape(params);
      return [outline, ...holes];
    }
    const { y, r } = profile(key, params);
    const side = y.map((v, i): [number, number] => [r[i], v]);
    return [[...side, ...side.map(([x, v]): [number, number] => [-x, v]).reverse()]];
  });
  const half = $derived(rings[0].reduce(([x, y], p) => [Math.max(x, p[0]), Math.max(y, p[1])], [0, 0]));
  const d = $derived(rings.map((ring) => `M${ring.map((p) => p.join(' ')).join('L')}Z`).join(''));
</script>

<svg viewBox={`${-half[0]} ${-half[1]} ${2 * half[0]} ${2 * half[1]}`} aria-hidden="true"><path {d} fill="currentColor" fill-rule="evenodd" /></svg>

<style>
  svg { display: block; width: 100%; height: 100%; }
</style>
