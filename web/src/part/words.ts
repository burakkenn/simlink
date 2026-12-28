/** What the screens of "Kendi parçan" say. */
import { dec, short } from '../lib/format';
import { t, tr } from '../lib/i18n.svelte';
import { ACTIVE, type PartJob } from './job';
import type { Beyond, Code, Face, FaceKind, PartRow, Say } from './api';

const FACE: Record<FaceKind, string> = {
  plane: 'Düz yüzey {a} × {b} mm', hole: 'Delik Ø{a} mm', cylinder: 'Silindir Ø{a} mm',
  inner: 'İç yuvarlatma R{a} mm', outer: 'Dış yuvarlatma R{a} mm', curved: 'Eğri yüzey',
};
const mm = (v: number) => dec(Number(v.toPrecision(3)));
export const faceName = (f: Face): string => t(FACE[f.kind], { a: mm(f.dims[0] ?? 0), b: mm(f.dims[1] ?? 0) });
export const sizeText = (size: number[]): string => `${size.map(mm).join(' × ')} mm`;
export function massText(grams: number): string {
  return grams >= 1000 ? `${short(grams / 1000)} kg` : `${short(grams)} g`;
}

export const G = 9.80665;
/** What a pressure comes to on its face; a flat one is pushed one way, a curved one from every side. */
export function totalText(face: Face, pressure: number): string {
  const force = pressure * face.area;
  return face.normal ? t('= {n} N, yaklaşık {kg} kg', { n: short(force), kg: short(force / G) }) : t('Yüzeye yayılan toplam: {n} N', { n: short(force) });
}
/** its mass and weight; '' without a density */
export const weightText = (grams: number | null): string => (grams ? `${massText(grams)}, ${short((grams / 1000) * G)} N` : '');

/** it does not carry this load; it does, or may, but look twice */
export const fails = (c: Code): boolean => c === 'over' || c === 'bent';
export const unsure = (c: Code): boolean => c === 'edge' || c === 'sharp' || c === 'rough' || c === 'close';

export interface Said { main: string; bad: boolean; amber: boolean; warn: string[] }

/** Buckling below this many times the load is always told about; BUCKLES in simlink/part/verdict.py */
const BUCKLES = 3;
/** What must be known of buckling and of sharp inner corners; `doctor`: Parça doktoru can round a corner of this part. */
export function sayShape(say: Say, doctor: boolean): string[] {
  const out: string[] = [], b = say.buckle;
  if (say.code === 'bent') out.push(t('İnce ve uzun parçalar basılınca akmadan önce burkulur. Parçayı kalınlaştır, kısalt ya da yükü azalt.'));
  else if (say.code === 'close') out.push(t('Gerilme düşük, ama ince ve uzun parçalar basılınca akmadan önce burkulur. Gerçek parça kusursuz olmadığından biraz daha erken de burkulabilir.'));
  else if (b != null && b <= 1) out.push(t('Parça bu yükte ayrıca burkulur (yana kaçıp çöker).'));
  else if (b != null && b < BUCKLES) out.push(t('Yük {n} katına çıkarsa parça burkulur (yana kaçıp çöker).', { n: short(b) }));
  if (say.buckle_ok === false) out.push(t('Burkulma hesaplanamadı. İnce bir parçaya basılıyorsa burkulup burkulmayacağını ayrıca kontrol et.'));
  if (say.corner) out.push(t('Yuvarlatılmamış bir iç köşe var. Oradaki gerilme bu hesapta görünenden yüksek olabilir.') + (doctor && say.corner === 'flat' ? ` ${t('Köşeyi yuvarlatınca ne olduğunu Parça doktoru dener.')}` : ''));
  return out;
}

/** The sentence of simlink/part/verdict.py and what else must be known. */
export function sayPart(row: PartRow, doctor = false): Said | null {
  const say = row.say, o = row.outputs;
  if (!say) return null;
  const s = short(o.s_watch), edge = o.s_edge == null ? '' : short(o.s_edge), y = say.yield == null ? '' : dec(say.yield);
  const p = say.yield ? short((100 * o.s_watch) / say.yield) : '';
  const main = {
    no_yield: () => t('Akma gerilmesi girilmedi, dayanıp dayanmadığını söyleyemem.'),
    over: () => t('Akma aşıldı: {s} MPa, sınır {y} MPa. Bu hesap akmaya kadar geçerli, sonuca güvenme.', { s, y }),
    sharp: () => t('Bu nokta keskin bir köşe olabilir; gerilme ağla artıyor, gerçek değer olarak alma.'),
    rough: () => t('Ağ yetersiz: gerilme yaklaşık, kesin karar verme.'),
    edge: () => t('Kenardan uzakta dayanıyor, ama sabit kenarda hesaplanan gerilme ({e} MPa) akmanın üstünde. Orası için kesin karar verilemez.', { e: edge }),
    holds: () => (say.edge_higher ? t('Dayanıyor: kenardan uzakta en yüksek gerilme, akmanın %{p} kadarı.', { p })
      : t('Dayanıyor: en yüksek gerilme, akmanın %{p} kadarı.', { p })),
    bent: () => t('Dayanmıyor: parça bu yükte burkulur (yana kaçıp çöker).'),
    close: () => t('Dayanıyor, ama pay az: yük {n} katına çıkarsa parça burkulur (yana kaçıp çöker).', { n: short(say.buckle ?? 0) }),
  }[say.code]();
  const warn = sayShape(say, doctor);
  if (say.edge_higher && say.code !== 'edge') {
    warn.push(t('En yüksek değer ({e} MPa) sabitlediğin yüzeyin kenarında. Orada ağ sıklaştıkça gerilme artabilir, gerçek değer olarak alma.', { e: edge }));
  }
  if (!say.settled && (say.code === 'no_yield' || say.code === 'over' || say.code === 'bent')) warn.push(t('Ağ yetersiz: gerilme yaklaşık.'));
  if (say.all_near) warn.push(t('Parçanın tamamı sabit yüzeye çok yakın; gerilme sabit kenarın etkisini de içeriyor.'));
  if (say.large) warn.push(t('Şekil değişimi parçanın kalınlığına göre büyük; bu doğrusal hesap şaşabilir.'));
  return { main, bad: fails(say.code), amber: unsure(say.code), warn };
}

/** on the screens that look at yield alone, for a part that buckles first */
export const ONLY_YIELD = 'Bu ince parça akmadan önce burkulabilir (yana kaçıp çökebilir); bu ekran yalnız akmaya bakıyor.';
/** The sentence of Canlı dene, for a load that was not solved itself. */
export function sayLive(q: { stress: number; edge: number; sy: number | null; carries: number | null; settled: boolean; large: boolean; changed: boolean; slender?: boolean }): Said {
  const warn: string[] = [], over = !!q.sy && q.stress > q.sy, edge = !!q.sy && !over && q.edge > q.sy, tight = !!q.sy && q.stress > q.sy / 1.5;
  const main = !q.sy ? t('Akma gerilmesi girilmedi, dayanıp dayanmadığını söyleyemem.')
    : over ? t('Bu yönde akıyor.')
    : !q.settled ? t('Ağ yetersiz, kesin karar verme.')
    : edge ? t('Kenardan uzakta dayanıyor.')
    : tight ? t('Dayanıyor, ama pay az.') : t('Dayanıyor.');
  if (over) warn.push(t('Akma başlayınca bu hızlı hesap yaklaşık olur. Kesin sonuç için ANSYS’te çöz.'));
  else if (q.changed) warn.push(t('Hızlı hesap: başka yönde ve malzemede gerilme biraz oynayabilir. Kesin karar için ANSYS’te çöz.'));
  if (edge) warn.push(t('Sabit kenarda hesaplanan gerilme ({e} MPa) akmanın üstünde. Orası için kesin karar verilemez.', { e: short(q.edge) }));
  if (!q.settled && (over || !q.sy)) warn.push(t('Ağ yetersiz: gerilme yaklaşık.'));
  if (q.large) warn.push(t('Şekil değişimi parçanın kalınlığına göre büyük; bu doğrusal hesap şaşabilir.'));
  if (q.slender) warn.push(t(ONLY_YIELD));
  return { main, bad: over, amber: !over && (edge || tight || (!!q.sy && !q.settled)), warn };
}

/** One sentence for a range; `codes`: of the sizes that were solved, `n`: all of them */
export function saySweep(codes: Code[], n: number): Said {
  const holds = codes.filter((c) => c === 'holds' || c === 'close').length, over = codes.filter(fails).length, open = codes.length - holds - over;
  const warn: string[] = [];
  if (codes.length < n) warn.push(t('{n} ölçü çözülemedi.', { n: n - codes.length }));
  if (codes[0] === 'no_yield') return { main: t('Akma gerilmesi girilmedi, dayanıp dayanmadığını söyleyemem.'), bad: false, amber: false, warn };
  if (open) warn.push(t('{n} ölçüde kesin karar verilemez; sonucunu açınca nedeni yazıyor.', { n: open }));
  const main = holds === n ? t('Bütün ölçülerde dayanıyor.') : over === n ? t('Hiçbir ölçüde dayanmıyor.') : t('{n} ölçünün {m} tanesi dayanıyor.', { n, m: holds });
  return { main, bad: over === n, amber: holds < n && over < n, warn };
}

/** Never more than was found: 1,16 is "1,1 kat". */
export const carries = (b: Beyond): string => {
  if (b.limit === null) return t('{n} kattan fazla', { n: short(b.limit_tried) });
  const by = b.limit < 1 ? 100 : 10;
  return t(b.limit_by === null && b.limit > 1 ? 'en az {n} kat' : '{n} kat', { n: short(Math.floor(b.limit * by + 1e-9) / by) });
};
/** The sentences of the result beyond yield; `slender`: the part buckles before it yields. */
export function sayBeyond(b: Beyond, slender = false): Said & { limit: string; note: string } {
  const p = short(Math.floor(100 * (b.limit ?? 0) + 1e-9)), s = short(100 * b.strain_limit), torn = b.limit_by === 'strain';
  const main = b.code === 'yields' ? t('Parça yer yer kalıcı şekil değiştiriyor, ama yükü taşıyor.')
    : b.code === 'elastic' ? t('Akmanın tam sınırında: kalıcı şekil değişimi çıkmadı, parça yükü taşıyor.')
    : torn ? t('Parça bu yükü taşımıyor: yükün %{p} kadarından sonra malzemenin kalıcı uzaması bir yerde %{s} sınırını geçiyor.', { p, s })
    : t('Parça bu yükü taşımıyor: yükün %{p} kadarına gelince çöküyor.', { p });
  const warn: string[] = slender ? [t(ONLY_YIELD)] : [];
  if (!b.settled && b.code !== 'breaks') warn.push(t('Ağ yetersiz: bu sayılar yaklaşık.'));
  if (b.edge) warn.push(t('Sabitlediğin yüzeyin kenarında kalıcı uzama %{s} sınırını geçiyor. Orası için kesin karar verilemez.', { s }));
  if (b.large) warn.push(t('Şekil değişimi parçanın kalınlığına göre büyük; bu hesap küçük şekil değişimi için, şaşabilir.'));
  return { main, warn, bad: b.code === 'breaks', amber: b.code === 'yields',
    limit: torn ? t('Taşıma payı: yük bu katına çıkınca malzeme bir yerde %{s}’ten çok uzar', { s }) : t('Taşıma payı: yük bu katına çıkınca parça çöker'),
    note: b.curve ? t('Aktıktan sonrası için malzemenin çekme testindeki eğrisi kullanıldı.')
      : t('Bu malzemenin çekme eğrisi yok. Aktıktan sonra hiç pekleşmediği kabul edildi, gerçek parça biraz daha dayanıklıdır. Çözerken Malzeme ekranında çekme testi açıksa ve parçada o malzeme seçiliyse onun eğrisi kullanılır.') };
}

const STAGE = { load: 'Yük adım adım veriliyor…', release: 'Yük kaldırılıyor…', limit: 'Parçanın en çok ne taşıdığı aranıyor…', ways: 'Parça birkaç yönde çözülüyor…' };
/** The state of the solve in the bar and beside Durdur */
export function partJobText(j: PartJob | null): string {
  if (!j || !ACTIVE.includes(j.state)) {
    if (!j || !j.rows.length || j.state === 'boşta') return j?.state === 'hata' ? t('Hata') : t('Boşta · çözümde İTÜ VPN gerekir');
    return j.state === 'durduruldu' ? t('Durduruldu') : j.state === 'hata' || !j.rows.some((r) => r.status === 'tamam') ? t('Hata') : t('Bitti');
  }
  if (j.stopping) return t('Durduruluyor…');
  if (j.state === 'ANSYS açılıyor') return t('Ağ örülüyor, ANSYS açılıyor…');
  if (j.mode === 'doctor') {
    const [, i, n] = (j.stage ?? '').split(' ').map(Number);
    return i ? t('{i}. değişiklik çözülüyor, toplam {n}…', { i, n }) : t('Denenecek değişiklikler aranıyor…');
  }
  if (j.mode === 'many') {
    const [, i, n] = (j.stage ?? '').split(' ').map(Number);
    return i ? t('{i}. ölçü çözülüyor, toplam {n}…', { i, n }) : t('Etkili ölçüler aranıyor…');
  }
  if (j.mode === 'beyond' || j.mode === 'live') return t(STAGE[(j.stage as keyof typeof STAGE | null) ?? (j.mode === 'live' ? 'ways' : 'load')]);
  return j.mode === 'refine' ? t('Ağ sıklaştırılıyor…') : j.n > 1 ? t('Çözülüyor… {i}. ölçü, toplam {n}', { i: Math.min(j.i + 1, j.n), n: j.n }) : t('Çözülüyor…');
}

/** Why the last solve has no result; null: it has, or nothing was solved. */
export function partFailed(j: PartJob | null): string | null {
  if (!j || ACTIVE.includes(j.state)) return null;
  const row = j.rows[0];
  if (j.state === 'durduruldu') return null;
  return j.error ? tr(j.error) : row && !j.rows.some((r) => r.status === 'tamam') ? tr(row.message) : null;
}
