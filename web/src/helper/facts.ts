/** What Yardımcı is told of the screen: sizes, material, loads and results, as they stand there. Never a file, its name or a folder. */
import { dec, short } from '../lib/format';
import { t, tr } from '../lib/i18n.svelte';
import { app } from '../lib/store.svelte';
import { flagText } from '../lib/view';
import { material as mat } from '../material/lib/store.svelte';
import { crack } from '../part/crack.svelte';
import { percent, sayCrack } from '../part/crackWords';
import { doctor } from '../part/doctor.svelte';
import { changeText, placeOf } from '../part/doctorWords';
import { many } from '../part/many.svelte';
import { live } from '../part/live.svelte';
import { otherTest, READY } from '../part/material';
import { part, type Screen as PartScreenName } from '../part/store.svelte';
import { carries, faceName, massText, partFailed, sayBeyond, sayPart, sizeText } from '../part/words';

/** ansys: the value was solved; only these are shown in green */
export interface Fact { id: string; what: string; value: string; ansys: boolean }
export interface Screen {
  place: string; facts: Fact[];
  faces?: { id: number; name: string; center: number[]; normal: number[] | null; held: boolean; loaded: boolean }[];
  changes?: { number: number; what: string; kinds: string[] }[];
  materials?: { name: string; E_GPa: number; yield_MPa: number; density: number }[];
  can: { plan: boolean; load: boolean; material: boolean; show: boolean; open: string[] };
}
const MOST_FACES = 60;
/** its address on this computer is nobody's business */
export const noPaths = (s: string): string => s
  .replace(/(?:\b[A-Za-z]:[\\/]|\\\\)(?:[^"'\n]*?\.\w{1,5}\b|[^"'\n]*[\\/][^\s"']*|[^\s"']*)/g, '…') // a folder may have spaces in it: up to the end of a file name, or the last \
  .replace(/[^\s"']+\.(?:ste?p|csv|xlsx?|txt|json|dat|db|png|zip)\b/gi, '…');

export const PLACES: Record<PartScreenName, string> = { result: 'Sonuç', doctor: 'Parça doktoru', mesh: 'Ağ yakınsaması', live: 'Canlı dene', crack: 'Kırık dedektifi', many: '1000 parça', tool: 'Sonuç', setup: 'Yüzeyler', material: 'Malzeme seçimi', sizes: 'Ölçüler', sweep: 'Bütün ölçüler', bodies: 'Parçalar', pick: 'Parça seçimi' };
/** screens without the menu on the right */
export const onPick = (): boolean => app.step === 'sim' && (part.bay === 'own' ? part.screen === 'pick' : app.view === 'pick');
export function place(): string {
  if (app.step === 'mat') return t('Malzeme');
  if (part.bay === 'own') return t(PLACES[part.screen === 'tool' ? part.extra : part.screen]);
  return t(app.view === 'pick' ? 'Hazır numuneler' : app.view === 'result' ? 'Sonuç' : 'Ölçüler');
}
/** the screens of Kendi parçan that can be opened now */
export function opens(): PartScreenName[] {
  if (app.step !== 'sim' || part.bay !== 'own') return [];
  if (!part.view) return ['pick'];
  const { row } = part;
  return (['setup', ...(part.many ? ['bodies'] : ['material', 'sizes']), ...(part.resultScreen ? [part.resultScreen] : []), ...(row ? ['mesh'] : []), ...(part.liveKey ? ['live'] : []), ...(part.crackKey ? ['crack'] : []), ...(part.manyKey ? ['many'] : []), ...(part.doctorKey ? ['doctor'] : [])] as PartScreenName[]).filter((q) => q !== part.screen);
}

export function screenNow(): Screen {
  const facts: Fact[] = [], say = (id: string, what: string, value: string | null | undefined, ansys = false) => { if (value) facts.push({ id, what, value: noPaths(value), ansys }); };
  const own = app.step === 'sim' && part.bay === 'own', { view, row } = part;
  const now: Screen = { place: place(), facts, can: { plan: false, load: false, material: false, show: false, open: opens() } };
  if (app.step === 'mat') {
    const m = app.material;
    say('has', 'a tensile test or a stress-strain table is open', mat.hasWork ? 'yes' : 'no');
    if (m) {
      say('E', 'elastic modulus from the test', `${dec(m.E / 1000)} GPa`);
      say('sy', 'yield stress from the test', `${dec(m.yield_stress)} MPa`);
      say('nu', 'Poisson ratio', dec(m.nu));
    }
    return now;
  }
  if (!own) {
    const { template } = app, r = app.view === 'result' ? app.look.row : null;
    if (app.view !== 'pick' && template) {
      say('kind', 'specimen', tr(template.title));
      template.params.forEach((p, i) => say(`p${i}`, tr(p.label), `${dec(r?.params[p.name] ?? app.base[p.name] ?? p.default)} ${p.unit}`));
      if (app.material && template.key !== 'plate') say('sy', 'yield stress of the material', `${dec(app.material.yield_stress)} MPa`);
    }
    if (r && template?.outputs) {
      Object.entries(template.outputs).forEach(([k, [name, unit]], i) => { const v = r.outputs[k]; if (typeof v === 'number') say(`o${i}`, tr(name), `${dec(v)} ${unit}`.trim(), true); });
      if (r.reference != null && template.reference_label) say('ref', tr(template.reference_label), dec(r.reference));
      if (r.ref_error_pct != null) say('off', 'difference from that reference', `%${short(r.ref_error_pct)}`, true);
      if (r.flags.length) say('flags', 'warnings of SimLink', r.flags.map(flagText).join('; '));
    }
    return now;
  }
  if (!view) return now;
  const { material: m } = part;
  say('size', 'size of the part (x, y, z)', sizeText(view.size));
  say('mass', 'mass of the part', part.mass ? massText(part.mass) : null);
  if (part.many) say('parts', 'an assembly; number of parts', String(view.bodies!.length));
  else if (m) {
    say('mat', 'material', part.mat.from ? t(otherTest(part.mat, app.material) ? 'Önceki çekme testi' : part.mat.from) : 'typed by hand');
    say('E', 'elastic modulus', `${dec(m.E / 1000)} GPa`);
    say('sy', 'yield stress', m.sy ? `${dec(m.sy)} MPa` : 'not given');
    say('rho', 'density', m.rho ? `${dec(m.rho)} g/cm³` : 'not given');
  }
  if (!part.fixed.length) say('held', 'faces that are held', 'none yet');
  part.loads.forEach((q, i) => { const f = part.face(q.face); if (f) say(`f${i + 1}`, `load on face ${q.face} (${faceName(f)}), ${q.dir === 'v' ? 'along a free direction' : `direction ${q.dir}, sign ${q.sign}`}`, `${q.text} ${q.unit}`); });
  if (part.weight) say('own', 'its own weight counts', 'yes');
  if (part.missing) say('miss', 'still missing before it can be solved', part.missing);
  if (part.sizing.changes.length) say('sized', 'sizes changed from the file', part.sizing.changes.map((c) => `${c.name}: ${c.text}`).join(', '));
  if (part.range.box) say('range', 'one size is solved at several values', `${part.range.name}: ${part.range.span}`);
  if (part.busy) say('busy', 'ANSYS is solving now', 'yes');
  const failed = partFailed(part.about);
  if (failed) say('err', 'the last solve did not work', failed);
  if (row) {
    const o = row.outputs, said = sayPart(row);
    say('s', 'highest stress away from the held edge', `${short(o.s_watch)} MPa`, true);
    if (o.s_edge != null) say('se', 'stress at the edge of the held face', `${short(o.s_edge)} MPa`, true);
    say('u', 'largest movement', `${short(o.u_max)} mm`, true);
    if (row.say?.factor) say('g', row.say.by_buckle ? 'safety factor (against buckling, which comes before yield here)' : 'safety factor (yield / highest stress)', short(row.say.factor), true);
    if (row.say?.buckle_ok) say('bk', 'buckling (linear, for this load)', row.say.buckle == null ? 'not before it yields' : `at ${short(row.say.buckle)} times the load`);
    if (said) say('said', 'what SimLink says of the result', [said.main, ...said.warn].join(' '));
    say('mesh', 'highest stress on every finer mesh', `${(row.mesh ?? []).filter((q) => q.value != null).map((q) => short(q.value!)).join(' → ')} MPa`, true);
    say('settled', 'the result stands still when the mesh gets finer', row.say?.settled ? 'yes' : 'no');
    if (part.job?.beyond) { const b = sayBeyond(part.job.beyond); say('past', 'calculation beyond yield', b.main); say('limit', 'how much of the load it can carry at most', carries(part.job.beyond), true); }
  } else if (part.job?.part?.id === view.id && !part.busy && !failed) say('old', 'there is no valid result', 'something was changed since the last solve, or nothing was solved');
  part.swept?.forEach((r, i) => { if (r.status === 'tamam') say(`r${i + 1}`, `highest stress at size ${i + 1} of the range, ${short(part.range.steps[i])} mm`, `${short(r.outputs.s_watch)} MPa`, true); });
  if (part.screen === 'live' && live.one) {
    say('ls', 'live screen: highest stress for the load shown there', `${short(live.stress)} MPa`, true);
    say('lf', 'live screen: load shown there', `${short(live.force)} N along ${live.dir.map((c) => short(c)).join(', ')}`);
  }
  if (part.screen === 'crack' && crack.spot && crack.now) {
    say('cs', 'broken part detective (the person marked where the part broke): what it says', sayCrack(crack.found, !!row?.say?.settled).main);
    say('cm', 'stress of the marked place as a share of the highest one, for the direction shown now', percent(crack.now.match), true);
    say('cf', 'load that starts to yield in that direction', `${short(Number(crack.now.force.toPrecision(3)))} N along ${crack.dir.map((c) => short(c)).join(', ')}`, true);
    say('cd', 'the same share for the direction that was entered', percent(crack.mine), true);
    if (crack.presses(crack.solved)) say('cp', 'about the entered direction', 'it pushes the marked place together; a load the other way round pulls it open');
  }
  if (part.screen === 'many') {
    say('mn', '1000 parts screen: of 1000 parts that differ a little, how many yield (statistics by SimLink on the ANSYS stress)', String(many.bent));
    say('ml', '1000 parts screen: mean load shown there', many.text(many.load));
    say('mg', '1000 parts screen: safety factor of the part as drawn at that load', short(many.factor));
    say('mr', '1000 parts screen: yielding parts per 1000 in the long run', short(1000 * many.share));
    say('ms', '1000 parts screen: load at which 1 in 1000 yields', many.text(many.safe));
    say('md', '1000 parts screen: differences the person assumes, 95 of 100 parts inside', `strength ±${short(many.dy)} %, load ±${short(many.df)} %, ${many.sizes.length ? `sizes ±${short(many.dt)} mm (${many.names.join(', ')})` : 'sizes not counted yet'}`);
    say('mw', '1000 parts screen: share of strength, load and sizes in the differences', many.why.map((q) => `${Math.round(100 * q)} %`).join(', '));
  }
  if (part.doctorKey && doctor.file) {
    const { file } = doctor;
    now.changes = doctor.tried.map((q) => {
      say(`d${q.i}s`, `highest stress with change ${q.i}`, `${short(q.s)} MPa`, true);
      say(`d${q.i}g`, `safety factor with change ${q.i}`, short(doctor.factor(q)), true);
      return { number: q.i, what: `${q.changes.map((c) => `${placeOf(c, view, doctor.all)} ${changeText(c)}`).join(' + ')}; volume ${short((100 * q.volume) / file.before.volume)} % of now`, kinds: q.changes.map((c) => c.what) };
    });
  }
  now.faces = [...view.faces].sort((a, b) => b.area - a.area).slice(0, MOST_FACES)
    .map((f) => ({ id: f.id, name: faceName(f), center: f.center.map((c) => Number(c.toPrecision(4))), normal: f.normal && f.normal.map((c) => Number(c.toFixed(2))), held: part.fixed.includes(f.id), loaded: part.loads.some((q) => q.face === f.id) }));
  now.materials = READY.map(([name, E, , sy, rho]) => ({ name, E_GPa: E, yield_MPa: sy, density: rho }));
  now.can = { ...now.can, plan: part.doctorFits, load: !part.busy, material: !part.busy && !part.many, show: !!now.changes?.length };
  return now;
}

export type Piece = { text: string } | { value: string; ansys: boolean };
/** The answer with the values of the facts in it: a number that nobody solved cannot come out green. */
export function pieces(text: string, facts: Fact[]): Piece[][] {
  return text.split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean).map((p) => p.split(/(\{\{\s*\w+\s*\}\})/).filter(Boolean).map((q): Piece => {
    const id = /^\{\{\s*(\w+)\s*\}\}$/.exec(q)?.[1], f = facts.find((x) => x.id === id);
    return !id ? { text: q } : f ? { value: f.value, ansys: f.ansys } : { text: '?' };
  }));
}
export const plain = (p: Piece[][]): string => p.map((q) => q.map((w) => ('text' in w ? w.text : w.value)).join('')).join('\n\n');
/** Its first `n` signs, for an answer that is still being written. */
export function cut(p: Piece[][], n: number): Piece[][] {
  const out: Piece[][] = [];
  for (const q of p) {
    const line: Piece[] = [];
    for (const w of q) {
      if (n <= 0) break;
      const s = 'text' in w ? w.text : w.value;
      line.push('text' in w && s.length > n ? { text: s.slice(0, n) } : w);
      n -= s.length;
    }
    if (line.length) out.push(line);
  }
  return out;
}
