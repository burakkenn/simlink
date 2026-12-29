// What the page itself (web/src/part/*.ts) says about solved cases: node page.mjs JOB.json OUT.json
import { readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

const web = fileURLToPath(new URL('../../web/', import.meta.url));
const { createServer } = await import(pathToFileURL(createRequire(web + 'package.json').resolve('vite')).href);
const server = await createServer({ root: web, configFile: false, logLevel: 'error', appType: 'custom', server: { middlewareMode: true, hmr: false, ws: false } });
const load = (name) => server.ssrLoadModule(`/src/part/${name}.ts`);
const job = JSON.parse(readFileSync(process.argv[2], 'utf8')), out = {};
try {
  if (job.live) {
    const { Vector3 } = await server.ssrLoadModule('three'), live = await load('live'), crack = await load(job.live.crack ?? 'crack');
    const { shape, dirs } = job.live, d = live.decodeLive(JSON.parse(readFileSync(job.live.file, 'utf8')), shape), scene = live.liveScene(d);
    const up = ([x, y, z]) => new Vector3(x - shape.middle[0], z - shape.middle[2], -(y - shape.middle[1]));
    out.live = dirs.map((dir) => {
      live.paint(d, scene, dir, d.N, 1);
      return { s: live.highest(d.watch, dir).value, edge: d.edge ? live.highest(d.edge, dir).value : null, u: live.highest(d.move, dir).value, field: Buffer.from(scene.frames[0].values.vonmises.buffer).toString('base64') };
    });
    out.worst = live.worstWay(d.watch);
    const round = live.lookRound(d.watch), surface = new crack.Surface(d.points, d.tris), axes = [[0, 0, -1], [1, 0, 0], [0, 1, 0], [0, 0, 1]];
    out.crack = (job.live.marks ?? []).map(({ at, dir }) => { // as crack.svelte.ts put(); older detectives took the point alone
      const foot = surface.at(up(at)), b = new crack.Broken(d, Object.assign(foot.p.clone(), foot), shape.diagonal, shape.thickness), f = b.find(round, axes), n = f.dots.filter((q) => q.peak >= 0.95).length;
      return { suspects: f.suspects, edge: f.edge, true_match: b.match(dir), true_opens: b.opening(dir).every((v, i) => v === dir[i]), fits: n / (round.length / 2) };
    });
  }
  if (job.many) {
    const m = await load('spread');
    out.many = job.many.map(({ sizes, parts }) => ({ reach: m.reach(sizes), s: parts.map((mm) => sizes.reduce((v, q, k) => v * m.effect(q, mm[k]), 1)) }));
  }
} finally { await server.close(); }
writeFileSync(process.argv[3], JSON.stringify(out));
