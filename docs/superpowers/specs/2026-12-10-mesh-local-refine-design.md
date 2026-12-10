# Gelişmiş ağ kontrolü: yerel değerler + "Ağı bir adım daha sıklaştır"

Tarih: 2026-12-10 · Durum: tasarım (kullanıcı önizlemeyi onayladı)
Önizleme: `2026-12-10-mesh-local-refine-preview-1.png` (Çöz'den sonra), `...-preview-2.png` (butondan sonra)

## Niyet

Bugün ağ yakınsaması yalnız ana çıktıya bakıyor (plaka: Kt, çekme/yassı/çentikli: F_max). Kuvvet
oturmuşken numunedeki yerel değerler (en yüksek gerilme, en büyük plastik gerinim) hâlâ ağa göre
değişiyor olabilir; kullanıcı bunu bilmiyor. ChatGPT incelemesinin bulduğu gerçek eksiklik buydu.

Kullanıcının istediği akış (kendi sözleriyle özetlenmiş):
1. Çöz bugünkü gibi çözer, durma kararını **ana çıktı** verir (süre değişmez).
2. Yerel değerler de izlenir; oturmayan varsa kart bunu söyler.
3. Kullanıcı isterse **"Ağı bir adım daha sıklaştır"** ile kaldığı ağın bir sonrakini çözdürür;
   baştan başlamaz, tabloya yeni satır eklenir. Gerektiği kadar tekrar basılabilir.
4. 3 veya daha çok ağ varsa "sonsuz ince ağda tahmini değer" (Richardson) gösterilir.

## Hedefler

- Çekme (yuvarlak), yassı ve çentikli şablonlarında iki yerel değer: **en yüksek von Mises
  gerilmesi** ve **en büyük eşdeğer plastik gerinim**, F_max anında (en büyük kuvvetin olduğu adım).
- Her ağ adımında bu değerler ağ geçmişine yazılır; değişimleri tabloda görünür.
- Son iki ağ arasında %2'den fazla değişen yerel değer varsa uyarı + buton.
- Buton: seçili çalışmadaki durum(lar)ı bir sonraki ağ seviyesinde çözer; sonuçlar, eğri, resimler,
  results.csv, ag_gecmisi.csv ve rapor en son ağdan gelir.
- Richardson tahmini: son üç ağdan, her izlenen değer için (ana çıktı dahil).

## Hedef olmayanlar

- Durma kuralı değişmez (A seçeneği reddedildi: yerel değer yüzünden otomatik sıklaştırma yok).
- Delikli plakaya yeni sütun yok: Kt zaten yerel bir değer (deliğin kenarındaki gerilme).
- GCI güven aralığı, hata çubuğu, "gözlenen mertebe" gösterimi yok; sadece tahmini değer.
- Sunucu yeniden başlarsa buton kaybolur (çalışma belleği gider); klasörden geri kurma yok.

## Anti-hedefler

- Kullanıcıya her yerel değeri "güvenilmez" diye bağırmak: uyarı sadece %2 sınırını aşanlar için.
- Butona basınca önceki ağların yeniden çözülmesi (zaman kaybı).
- Plastik gerinim gibi ağa çok duyarlı bir değerin oturmamasını "hata" gibi göstermek: bu fiziğin
  doğası, uyarı turuncu, durum "tamam" kalır.

## Kısıtlar

- Ağ seviyesi sınırı: en fazla 6 ağ (seviye 0–5). Bugünkü otomatik çözüm en çok 4 ağ (MAX_LEVEL 3)
  kullanır; buton 5. ve 6. ağı açar. Sınıra gelince buton kaybolur, "En ince ağa (6. ağ) ulaşıldı"
  yazar. Kullanıcı "en fazla 6. ağa kadar" yazısını istemedi: butonun yanında yazmaz.
- Ağ inceltme oranı şablona göre: plaka/çekme/çentikli 2B, eleman boyu her adımda yarıya
  (r = 2); yassı 3B, eleman boyu √2'ye bölünür (r = √2). Richardson bu oranı kullanır.
- Aynı anda tek iş: sıklaştırma bir çözüm işidir; Çöz ve ters çözüm sürerken başlamaz, onlar da
  sıklaştırma sürerken başlamaz (bugünkü meşgul kuralı).
- VPN/ANSYS hatası, durdurma: mesajlar bugünkü Çöz'deki gibi, ama **önceki ağdaki iyi sonuçlar asla
  silinmez** (bkz. Çözücü: durdurma ve çökme). *(Benim kararım, builder check sonrası.)*
- Önizlemeler açık temada; UI metinleri Türkçe.

## Yaklaşım

Tek mantıklı yol: mevcut ağ adımlarının üstüne eklemek. Şablonların `solve(mapdl, p, mesh_level)`
fonksiyonu zaten istenen seviyeyi kurup çözüyor; sıklaştırma sadece `mesh_level = son + 1` ile bir
çözüm daha demek. Diğer yollar elendi:
- Her basışta baştan çözmek: kullanıcının "kaldığı yerden" isteğine ters, yassıda saatler alır.
- Yerel değerler için ayrı, sadece çentik bölgesini incelten bir ağ (alt-model): çok daha büyük iş,
  sonuçlar mevcut grafiklerle karşılaştırılamaz.

## Tasarım

### Şablonlar
- Her şablon `local_outputs`: izlenen yerel değerlerin listesi (anahtar, Türkçe etiket, birim).
  Çekme/yassı/çentikli: `seqv_max` "en yüksek gerilme" (MPa), `epeq_max` "en büyük plastik
  gerinim" (–). Plaka: boş liste.
- `mesh_dim`: 2 (2B şablonlar) ya da 3 (yassı). Richardson oranı sabit sayı değil, gerçek eleman
  sayılarından hesaplanır: r = (n_ince / n_kaba)^(1/mesh_dim), her iki adım için ayrı (r21, r32).
  Yassıda kalınlık katman sayısı yuvarlandığı için adımlar eşit değil. *(Benim kararım.)*
- `solve` çıktısına bu anahtarlar eklenir. Değerler F_max'ın olduğu sonuç adımında, bütün model
  üzerinde en büyük değer olarak okunur (çentikli: çentik dibi zaten en büyük değerin yeri; çekme:
  boyun bölgesi). Yassı modelde sekizde bir simetri en büyük değeri değiştirmez.
- Sahte ANSYS (`webapi/fake.py`) bu değerleri de üretir; ağa göre yavaş oturan (ör. plastik gerinim
  2. ağda %10+ değişen, 3. ağda %2 altına inen) sayılarla, ki e2e testi butonu görebilsin.

### Çözücü (`simlink/runner.py`)
- Ağ geçmişi satırı: `{"level", "n_elem", "value", "local": {anahtar: değer}, "seconds"}`.
- Durma kuralı aynı (ana çıktı). Bitince her yerel değer için son iki ağ arasındaki değişim
  hesaplanır; %2'yi aşan varsa `CaseResult.flags` içine `"yerel değer oturmadı"` eklenir ve hangi
  değerin oturmadığı ayrı bir alanda (`unsettled_local`) tutulur.
- Yeni fonksiyon: bir durumu `son seviye + 1`'de çözer, ağ geçmişine ekler, çıktıları/eğriyi/
  referans karşılaştırmasını/bayrakları yeni ağa göre yeniden hesaplar, resimleri yeniden üretir ve
  klasörü (`results.csv`, `case_XXX_curve.csv`, `ag_gecmisi.csv`) yeniden yazar. Seçilen ağ artık
  yeni ağdır. "ağ yetersiz"/"ağ yakınsamadı" bayrakları da yeni duruma göre yeniden değerlendirilir.
- Yeni ağ çözülemezse (`ConvergenceError`): önceki sonuçlar korunur, satır "çözülemedi" olarak
  ağ geçmişine eklenir, kart "6. ağ çözülemedi; sonuçlar 5. ağdan" der (bugünkü "ağ yakınsamadı"
  mesajıyla aynı dil), buton bir daha gösterilmez.
- **Durdurma ve çökme:** sıklaştırma kendi döngüsünde koşar (run_study'yi kullanmaz). Durdur'a
  basılırsa ya da ANSYS ölürse, henüz yeni ağı çözülmemiş durumlar önceki ağdaki sonuçlarını aynen
  korur; sadece "sıklaştırma yarıda kesildi" mesajı eklenir, "hata" olmazlar. Klasör en son tutarlı
  hâliyle kalır. *(Benim kararım.)*
- **Hangi durum sıklaştırılabilir:** durumu "tamam" olan, sınıra ulaşmamış ve izlenen değerlerden
  **herhangi biri** (ana çıktı dahil) son iki ağ arasında %2'den fazla değişen her durum. Yani
  sıklaştırma yerel değeri oturtup ana çıktıyı yeniden %2'nin üstüne iterse ("ağ yetersiz") buton yine
  görünür. Kartta "hepsi oturdu" yalnızca ana çıktı ve bütün yerel değerler ≤%2 olunca yazar; karışık
  durumda uyarı oturmayan değerleri sayar. *(Benim kararım.)*
- Richardson: son üç ağın değerleri f1 (kaba), f2, f3 (ince) ve oran r ile
  p = ln((f1−f2)/(f2−f3)) / ln r; f∞ = f3 + (f3−f2)/(r^p − 1). Oranlar eşit değilse (r21 ≠ r32)
  p, Roache'un düzensiz oran için sabit nokta yinelemesiyle bulunur; r = r32 ile f∞ hesaplanır. Farklar aynı işaretli değilse
  (salınım) ya da f2 = f3 ise tahmin verilmez ("—"). Kartta ve raporda gösterilir.

### İş ve API (`webapi/jobs.py`, `webapi/main.py`)
- Çözüm işi son çalışmanın şablon nesnesini, durumlarını ve sonuçlarını bellekte tutar.
- `POST /api/run/refine`: son çalışma bittiyse ve sıklaştırılacak durum varsa, arka planda bir
  sıklaştırma işi başlatır. Hangi durumlar: "yerel değer oturmadı" bayrağı olan, durumu "tamam" olan
  ve sınıra ulaşmamış her durum (taramada birden çok olabilir), her biri bir adım. İş durumu bugünkü
  gibi `/api/run` üzerinden izlenir (ilerleme "Ağ sıklaştırılıyor · 1/2").
- Durum yanıtı her satır için: izlenen yerel değerler ve değişimleri, oturmayanlar, Richardson
  tahminleri, sonraki ağın tahmini süresi, sınıra ulaşıldı mı.
- Tahmini süre: son ağın çözüm süresi × (son ağ / önceki ağ eleman sayısı oranı)^1,2; aralık olarak
  yuvarlanır ("1–2 dk", "10–20 dk").
- Ters çözüm son çalışmanın seçili ağ seviyesini kullanmaya devam eder; sıklaştırmadan sonra
  daha ince ağla (daha yavaş) koşar. Bu bilinçli: ağ ne ise ters çözüm de onu kullanır.

### Arayüz (`web/src/components/MeshCard.svelte` ve ilgili store/view)
- Önizlemedeki gibi: tabloya yerel değer + değişim sütunları (plakada yok). Açıklama satırı:
  "...kuvvet değişmeyince durdu. Boyundaki en yüksek gerilme ve plastik gerinim de izlenir."
- Oturmayan varsa turuncu uyarı (hangi değer, ne kadar değişti, sınır %2) + "Ağı bir adım daha
  sıklaştır" butonu + yanında "N. ağ · tahmini X dk". "en fazla 6. ağa kadar" YAZMAZ.
- Hepsi oturduysa "✔ N. ağda hepsi oturdu (sınır %2). Grafik, tablo ve resimler bu ağdan."
- 3+ ağ varsa: "Sonsuz ince ağda tahmini değer (Richardson): ..." satırı.
- Grafik değişmez (ana çıktı). Sıklaştırma sürerken buton kapalı ve üst şerit bugünkü gibi
  ilerlemeyi gösterir.
- Sonuç tablosunda (RunCard) uyarı sütunu yeni bayrağı gösterir.

### Rapor
- Ağ yakınsaması bölümünün tablosu yeni sütunları ve (varsa) Richardson satırını içerir.

## Kalan kararlar (yapanın)

- Yerel değerlerin ANSYS'ten okunma komutları (PyMAPDL post1, F_max adımını seçme).
- Ağ geçmişi CSV'sinin sütun adları; geriye dönük okuma (eski klasörlerde yerel sütun yok).
- Taramada birden çok durum varken kart hangi durumu gösteriyorsa butonun o durumu mu yoksa
  oturmayanların hepsini mi sıklaştıracağı: tasarım "hepsi" diyor; arayüz bunu metinde belirtmeli
  ("2 durum sıklaştırılacak").

## Gerçek ANSYS ölçümleri (2026-12-10)

| Numune | Çöz | Ağ | en yüksek gerilme (MPa) | en büyük plastik gerinim | son değişim |
|---|---|---|---|---|---|
| Yuvarlak, ornek_celik D10 L0 50 | 64 sn | 2 (595 → 2368 eleman) | 622,2 → 622,3 | 0,2032 → 0,2033 | %0,003 / %0,02 |
| Çentikli AP50 r3.18 | 49 sn | 2 (647 → 2544 eleman) | 685,3 → 686,5 | 0,1667 → 0,1688 | %0,2 / %1,2 |
| Çentikli, zorla bir sıklaştırma | 127 sn (3. ağ 110 sn; tahmin 154 sn) | 3 (9476 eleman) | 686,6 | 0,1690 | %0,02 / %0,2 |

Sonuç: bu iki gerçek modelde kuvvet anındaki yerel değerler Çöz ile zaten oturuyor; buton çıkmıyor.
Zorla sıklaştırma gerçek ANSYS'te klasörü (ag_gecmisi.csv, results.csv, resimler) doğru yeniden yazdı.
Richardson F_max için "—" (fark salınımlı), yerel değerler için 686,7 MPa ve 0,1691 verdi.
