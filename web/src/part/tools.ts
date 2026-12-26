/** The four tools beside a solved part: their names, and why one of them cannot be used now. */
export type Tool = 'live' | 'crack' | 'doctor' | 'many';
/** ask: the question it answers; what: said on its page before it has worked on this part */
export const TOOLS: { id: Tool; name: string; ask: string; what: string }[] = [
  { id: 'live', name: 'Canlı dene', ask: 'Yükü elinle çevir', what: 'Yükün yönünü ve malzemeyi değiştir, sonucu hemen gör.' },
  { id: 'crack', name: 'Kırık dedektifi', ask: 'Bunu hangi yük kırdı?', what: 'Parçan kırıldıysa yerini göster, onu kırmış olabilecek yük yönlerini bulsun.' },
  { id: 'doctor', name: 'Parça doktoru', ask: 'Neresini değiştirsem?', what: 'Küçük değişiklikleri tek tek dener; hangisi parçayı güçlendirir, nereden hafifler, söyler.' },
  { id: 'many', name: '1000 parça', ask: '1000 taneden kaçı dayanmaz?', what: '1000 parça üretsen kaçı kalıcı şekil değiştirir, gösterir.' },
];

/** What stands in the way. */
export type Why = 'bodies' | 'range' | 'loads' | 'weight' | 'pressure' | 'play' | 'yield';
export interface Case { bodies: boolean; range: boolean; loads: string[]; weight: boolean; play: boolean; yields: boolean }
/** The same conditions as simlink/part/live.py, doctor.py and many.py; null: it can be used. */
export function whyNot(tool: Tool, q: Case): Why | null {
  const turned = tool === 'live' || tool === 'crack';
  if (q.bodies) return 'bodies';
  if (q.range) return 'range';
  if (turned && q.loads.length > 1) return 'loads';
  if (q.weight && tool !== 'doctor') return 'weight';
  if (turned && q.loads[0] !== 'N') return 'pressure';
  if (tool !== 'doctor' && q.play) return 'play';
  if (!q.yields && tool !== 'live') return 'yield';
  return null;
}
/** short: under the name; long: on its page; fix: the screen where it can be put right, and what the button there says */
export const WHY: Record<Why, { short: string; long: string; fix: ['setup' | 'sizes' | 'material', string] | null }> = {
  bodies: { short: 'Tek parçalı dosyada çalışır', long: 'Bu dosyada birden çok parça var. Bu araç yalnız tek parçalı dosyada çalışır.', fix: null },
  range: { short: 'Ölçü aralığı açıkken çalışmaz', long: 'Parça bir ölçü aralığında çözüldü. Bu araç tek bir ölçüyle çözülmüş parçada çalışır.', fix: ['sizes', 'Ölçüleri düzenle'] },
  loads: { short: '{n} yük var, tek yükle çalışır', long: 'Bu parçada {n} ayrı yük var. Bu araç tek bir yükün yönünü çevirerek hesap yapar, bu yüzden bir yük kalmalı.', fix: ['setup', 'Yükleri düzenle'] },
  weight: { short: 'Kendi ağırlığı açıkken çalışmaz', long: 'Parçanın kendi ağırlığı da hesaba katılmış. Bu araç yalnız uyguladığın yükle hesap yapar.', fix: ['setup', 'Yükleri düzenle'] },
  pressure: { short: 'Basınçla değil, kuvvetle çalışır', long: 'Yük basınç (MPa) olarak girilmiş. Bu araç yönü çevrilebilen bir kuvvetle (N) çalışır.', fix: ['setup', 'Yükleri düzenle'] },
  play: { short: 'Pim boşluğu varken çalışmaz', long: 'Pimle delik arasında boşluk var. Kuvvet değişince pimin yaslandığı yer de değişir, bu araç ise gerilmenin kuvvetle doğru orantılı büyüdüğünü sayar.', fix: ['setup', 'Yükleri düzenle'] },
  yield: { short: 'Malzemenin akma gerilmesi gerekir', long: 'Malzemenin akma gerilmesi girilmemiş. Bu araç parçanın ne zaman dayanmadığını ona bakarak bulur.', fix: ['material', 'Malzemeyi düzenle'] },
};
