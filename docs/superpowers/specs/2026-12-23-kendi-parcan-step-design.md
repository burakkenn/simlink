# SimLink: kendi parçan (STEP dosyası açma) (tasarım)

Kullanıcı 2026-12-23'te denemeyi istedi, gerçek ANSYS denemesi tuttu, etkileşimli önizlemeyi koyu temada onayladı.
Önizlemenin kodu: `2026-12-23-kendi-parcan-onizleme.html` (`data.js` olmadan açılmaz; yerleşim, metin ve dosya simgesi için
örnektir). Önizlemedeki pembe "YENİ" etiketleri, "Önizleme" yazısı ve hazır sonuçlarla ilgili uyarılar uygulamaya girmez.

## Amaç ve neden
SimLink bugün yalnızca kendi üç numunesini çözüyor. Bu özellikle kullanıcı herhangi bir CAD programından aldığı parçayı
açar, yüzeylerine dokunarak nereden tutulduğunu ve nereye yük bindiğini söyler, ANSYS'te çözer ve "dayanır mı?"
sorusuna cevap alır. Belirli bir ödev için değil, genel olarak işe yarasın diye yapılıyor.

**Başarı ölçüsü:** ANSYS bilmeyen biri STEP dosyasını seçip birkaç dokunuşla doğru sonuca ulaşır; sonucun güvenilmez
olduğu yerde uygulama bunu kendisi söyler.

## Kapsam
**Var:** tek parça katı gövde, STEP (`.step`, `.stp`), statik, doğrusal elastik, sabit yüzey, kuvvet (N), basınç (MPa),
gerilme ve yer değiştirme, güvenlik katsayısı, kendi ağırlığı (isteğe bağlı), akma aşılınca istenirse akmadan sonrası, PDF/Word raporu, Geçmiş'ten yeniden açma.

**Yok (ilk sürüm):** montaj ve temas (sonra eklendi: 2026-12-24-montaj-design.md), ölçü değiştirme ve tarama, moment, titreşim,
burkulma, ısı, IGES/STL, çatlak başlangıcı, ters çözüm, Geçmiş'te Karşılaştır. Olmayan düğme parça için
gösterilmez.

**Olmaması gereken:** sessizce yanlış sayı. Keskin köşede ya da sabit kenarda artıp duran bir gerilme "gerçek değer" gibi
verilmez; eksik okunan bir parça çözülmez; ANSYS'ten gelmeyen renk gösterilmez.

## Yollar
| Yol | Artısı | Eksisi |
|---|---|---|
| **Gmsh okur ve ağ örer, MAPDL çözer (seçilen)** | Çözüm başına birkaç saniye, bugünkü ANSYS bağlantısı ve sonuç yolu aynen kalır, yüzey numaraları ağa taşınır | Yeni bir kurulum parçası (yaklaşık 100 MB), AGPL lisansı |
| ANSYS Mechanical'i arkada çalıştırmak | Kendi STEP okuyucusu ve ağı | Açılışı ağır ve yavaş, SimLink'in MAPDL yoluna uymuyor |
| STEP'i MAPDL'e doğrudan okutmak | Yeni kurulum yok | Denenmedi; ayrı CAD lisansı ve dönüştürme gerekebilir, yüzey eşlemesi belirsiz |

Kullanıcı denemeden önce anlatılan ilk yolu onayladı.

## Denemenin gösterdikleri
- Delikli plaka, STEP'ten: kalınlık ortalaması 126,3 MPa; SimLink'in 2D hesabı 125,8 MPa (%0,4 fark). Orta kalınlıktaki
  tepe yaklaşık %3 yüksek; bu gerçek 3D etkidir, hata değildir.
- Ankastre kiriş: gerilme teorinin 0,9998 katı, sehim %0,5 farklı. Tepki kuvvetleri yüke eşit.
- Keskin iç köşe: 45 → 52 → 68 MPa, oturmuyor. R3 köşe: 67,8 / 68,2 / 67,8 MPa, oturuyor. Sabit deliğin kenarı: 268 → 362, oturmuyor.
- Süre: 48 bin düğümde 4 s, 259 bin düğümde 101 s.
- ANSYS kenar ortası düğümlerde gerilmeyi 0 döndürüyor: **yalnızca köşe düğümleri okunur.**

## Ekranlar
1. **Seçim:** sol üstte "Kendi parçan | Hazır numuneler". Hangisi seçiliyse yalnızca o görünür; öbürü ekranın tamamen
   dışındadır (kullanıcının kesin isteği). Kendi parçan: ortada metal dosya, üstünde Manrope 800 ile kabarık koyu STEP
   yazısı, altta "STEP dosyası seç". Dosya sürüklenip bırakılabilir de. Hazır numuneler: bugünkü üç numune, "Bunu incele".
   SimLink en son kullanılan tarafta açılır, ilk açılışta "Hazır numuneler" (*benim kararım*).
2. **Hazırlık:** parça ortada, sürükleyerek döner. Sağda dosya adı, dış ölçüler, kütle; malzeme satırı; "Sabitle / Yük uygula";
   seçilen yüzeylerin listesi; Çöz. Yüzeye dokunmak seçer, yeniden dokunmak kaldırır. Mavi sabit, turuncu yük. Bir yüzey
   aynı anda ikisi birden olamaz. Yük: büyüklük, N ya da MPa, yön (Dik, X, Y, Z), Ters çevir. Eğri yüzeyde N için yalnızca
   X/Y/Z, basınç için yalnızca Dik vardır. Her şey tamamlanmadan Çöz basılmaz, altında nedeni yazar.
3. **Sonuç:** karar cümlesi, varsa kenar uyarısı, güvenlik katsayısı, en yüksek gerilme, en çok yer değiştirme, "Yükü uygula"
   kaydırıcısı, renk ölçeği, Gerilme / Yer değiştirme. Sayı etiketi en yüksek noktada durur; görünüm o noktaya döner.
   Alt satırda "Ağ" ve "Klasörü aç". "‹ Yüzeyler" seçimleri bozmadan geri döner.
4. **Malzeme sayfası:** önizlemede yoktu. Malzeme satırına basınca açılır: E (GPa), ν, akma (MPa), yoğunluk (g/cm³) kutuları.
   Malzeme adımında malzeme varsa E, ν ve akma ondan dolar, kaynağı yazar. Yoksa kutular boştur; üstte kısa bir hazır liste
   vardır (Al 6061-T6, S235 çeliği, 304 paslanmaz, Ti-6Al-4V), değerler "tipik değer" diye işaretlenir (*benim kararım*).
   **Kendiliğinden malzeme seçilmez;** E ve ν olmadan Çöz basılmaz. Akma boş kalabilir: o zaman güvenlik katsayısı ve
   "Dayanıyor" çıkmaz. Yoğunluk boşsa kütle yazılmaz. **Kodlanmadan önce koyu temada önizlemesi gönderilir.**

Metinler Türkçe ve İngilizce, mevcut `i18n` yolundan. Klavyeyle de kullanılır: listedeki yüzeylerin düğmeleri vardır.

## Hesap kuralları
- **Birim:** STEP'teki birim okunur, her şey mm'ye çevrilir. Dış ölçüler ekranda yazdığı için yanlış birim göze çarpar.
- **Ağ:** ikinci dereceden dört yüzlü, SOLID187. Gmsh'in son iki kenar ortası düğümü ANSYS sırasına çevrilir. İlk eleman boyu
  parçanın köşegeninin 1/25'i, eğri yüzeylerde daha sık (*benim kararım, uygulamada ölçülür*).
- **Ağ adımları yereldir:** her adımda, izlenen değerin çıktığı noktanın çevresinde (dört eleman uzağa kadar) eleman boyu yarıya iner, parçanın
  geri kalanında 1,25'e bölünür. Her yeri yarıya indirmek düğüm sayısını yaklaşık 8 katına çıkarır, bu yüzden kullanılmaz.
  En fazla dört ağ ve 300 bin düğüm. `runner`'ın %2 kuralı izlenen değere uygulanır.
- **İzlenen değer:** sabit yüzeylerden köşegenin %4'ünden uzak köşe düğümlerindeki en yüksek von Mises gerilmesi. Yerel değer: en çok
  yer değiştirme. Sabit kenardaki en yüksek gerilme ayrı bir çıktıdır, oturması beklenmez. Parçanın tamamı bu uzaklığın
  içindeyse tüm parça izlenir ve uyarı yazılır.

**Karar tablosu** (yukarıdan ilk uyan satır; sıralama ve cümleler uygulamada aynen):

| Durum | Karar cümlesi | Güvenlik katsayısı |
|---|---|---|
| Akma girilmemiş | Yalnızca sayılar | yok |
| İzlenen değer akmayı aşıyor | "Akma aşıldı… sonuca güvenme" | gösterilir (1'in altında) |
| En az üç ağ var, değer artıyor ve son artış öncekinden küçük değil | "Bu nokta keskin bir köşe olabilir; gerilme ağla artıyor, gerçek değer olarak alma" | yok |
| Değer başka bir nedenle oturmamış ya da tek ağ var | "Ağ yetersiz: gerilme yaklaşık, kesin karar verme" | yok |
| Değer oturmuş, sabit kenardaki gerilme akmayı aşıyor | "Kenardan uzakta dayanıyor, ama sabit kenarda hesaplanan gerilme akmanın üstünde. Orası için kesin karar verilemez" | "kenardan uzakta" etiketiyle |
| Değer oturmuş, her yer akmanın altında | "Dayanıyor: …" | gösterilir |

- **Hangi sayı nerede:** paneldeki gerilme ve Geçmiş'teki özet izlenen değerdir. Renk ölçeğinin tepesi, sayı etiketi ve görünümün
  döndüğü nokta parçanın tamamındaki en yüksek değerdir. İkisi farklıysa kenar uyarısı aradaki farkı söyler. Oturmayan
  değerin yanında "yaklaşık" yazar.
- **"Ağı bir adım daha sıklaştır"** Ağ sayfasında, yalnızca izlenen değer ya da yer değiştirme oturmadıysa ve sonraki ağ 300 bin
  düğümü aşmayacaksa sunulur.
- **Büyük şekil değişimi uyarısı:** en çok yer değiştirme, ortalama kalınlığın (2 × hacim / yüzey alanı) yarısını aşarsa "Şekil değişimi
  parçanın kalınlığına göre büyük; bu doğrusal hesap şaşabilir" yazılır (*benim kararım*).
- **Sabit yüzey:** bütün düğümlerinde üç yön sıfır. Tek yüzey yeterlidir.
- **Kuvvet:** yüzeye eşit yayılır; 6 düğümlü üçgende her kenar ortası düğüme alanın üçte biri. Dik yön, düz yüzeyde gövdenin
  içine doğrudur; Ters çevir dışarı çeker. **Basınç:** her yerde yüzeye dik, içeri doğru; eğri üçgenlerin üzerinde
  integrali alınıp düğüm kuvvetine çevrilir (SURF154'ün yaptığı işin aynısı, ANSYS'siz de denenebilir).
- **Denge denetimi:** tepki toplamı ile uygulanan toplam yük arasındaki fark, yük büyüklükleri toplamının (Σ|F| + Σ basınç × alan)
  %0,1'ini aşarsa sonuç verilmez, hata yazılır. Böylece deliğin içindeki basınç gibi toplamı sıfır olan yükler de doğru denetlenir.
- **Akma aşılırsa** sonuç gösterilir ama "Akma aşıldı… sonuca güvenme" yazılır. Kaydırıcı doğrusal ölçekler (küçük şekil değişimi).
- **Güvenlik katsayısı** = akma / izlenen gerilme.
- **Akmadan sonrası** (`simlink/part/beyond.py`): yalnız "Akma aşıldı" sonucunda, düğmeyle. Küçük şekil değişimi, izotrop
  sertleşme; çözüm sırasında Malzeme adımındaki testin E, ν ve akması parçanınkiyle aynıysa onun eğrisi (`inputs.json`,
  `part_curve`), yoksa hiç sertleşmeyen malzeme. Yükle, kaldır, yeniden yükle, taşıyamayana kadar artır (en çok 4 kat).
  Pay, çökmeden ya da sabit yüzeylerden uzakta %5 plastik gerinimden (eğri daha kısaysa onun sonundan) önceki son yüktür
  ve ilk ağda aranır; renkler ve öbür sayılar ikinci ağdandır. İki ağ ayrışırsa "yaklaşık" denir. Ekrandaki pay hep aşağı yuvarlanır.

## Yapı
- `simlink/part/mesher.py`: Gmsh'i kullanan tek dosya. **Ayrı bir süreç** olarak çalışır (`python -m simlink.part.mesher`):
  bozuk bir dosya SimLink'i kapatamaz, Durdur süreci sonlandırabilir. İki iş: *oku* (yüzeyler, ölçü, hacim, çizim üçgenleri)
  ve *ağ ör* (düğümler, elemanlar, yüzey başına üçgenler). Süre sınırı okumada 60 s, ağda 300 s.
- `simlink/part/template.py`: `key = "part"`; bugünkü `Template` arayüzü (`validate`, `solve`, `reference` → None, `save_scene`),
  yani `run_study`, `refine_study`, Durdur ve çalışma klasörü olduğu gibi kullanılır.
- `simlink/scene3d.py`: aynı dosya biçimi, `shape: "solid"`, ayna yok, tek kare; türler `vonmises` ve `deform`.
- `webapi/part.py`: `POST /api/part/open` (yükle, oku; kimlik, yüzeyler ve çizim döner), çalıştırma, durdurma,
  sıklaştırma, sahne ve eski çalışmayı açma. Parçanın kendi işi vardır: numunelerin sayfası parçayı hiç görmez. Aynı anda tek çözüm sürer.
- **Çalışma klasörü:** `…_part`, içinde STEP dosyasının kopyası ve `inputs.json`'da yüzeyler, yükler, malzeme. Geçmiş'te dosya
  adı ve en yüksek gerilmeyle görünür; açılınca sonuç ve seçimler ANSYS'siz geri gelir.
- **Yüzey numarası** (iki parçaya bölünmüş bir delik tek yüzey sayılır) yalnızca aynı dosyada anlamlıdır: STEP'in özeti (SHA-1) saklanır; dosya değiştiyse seçimler taşınmaz.
- **Arayüz:** `web/src/part/` altında ayrı durum dosyası ve ekranlar; `store.svelte.ts` büyütülmez. Dosya simgesi ve harflerin
  çizgileri önizlemeden alınır (yazı tipi indirilmez). `TemplateKey` kullanan yerler parçada numune ölçüsü aramayacak
  şekilde gözden geçirilir.
- Sahte ANSYS (`SIMLINK_FAKE_MAPDL`) parça için de sonuç üretir. Gmsh sahte kipte de gerçektir.

## Kurulum ve lisans
- `requirements.txt`'e `gmsh>=5.0,<6`. Gmsh yoksa SimLink yine açılır; parça açılırken "Gmsh kurulu değil" ve kurma
  komutu gösterilir, hazır numuneler etkilenmez.
- Kurulan Gmsh 5.0.0 paketi lisansını **AGPLv3+** olarak bildiriyor. Kendi bilgisayarında kullanmaya engel değildir. SimLink deposu
  herkese açık ve lisans dosyası yok: Gmsh depoya konmaz, kullanan kendi kurar. SimLink bir gün Gmsh ile paketlenip
  dağıtılırsa ya da internetten hizmet olarak açılırsa AGPL koşullarına önce bakılmalıdır.

## Hata durumları (hepsi sade cümleyle)
| Durum | Ne olur |
|---|---|
| STEP değil, bozuk, boş | "Bu dosya okunamadı", seçim ekranında kalınır |
| Birden çok gövde | "Dosyada N parça var, şimdilik tek parça açılıyor" |
| Yalnızca yüzey, kapalı hacim yok | "Bu dosyada katı gövde yok" |
| 50 MB'tan büyük dosya | Açılmaz, sınır söylenir |
| Ağ örülemedi | Hangi adımda kaldığı ve sadeleştirme önerisi |
| ANSYS açılmadı | Bugünkü ileti, seçimler durur |
| Yeni dosya açılırken çözüm sürüyor | Reddedilir, "önce bitsin ya da durdur" |

## Doğrulama
- **Gmsh ile, ANSYS'siz:** denemedeki plaka, kiriş, L parça ve braket testte üretilir. Yüzey sayısı, hacim, birim (inç dosyası dahil),
  düğüm sırası (her elemanda pozitif hacim), yük toplamı, bozuk ve çok gövdeli dosya.
- **Gerçek ANSYS ile, elle** (`validation/` altına; uygulamanın gösterdiği tepe değil, teoriyle aynı yerdeki değer ölçülür):
  plakada delik kenarının kalınlık ortalaması SimLink'in 2D hesabına göre %1; kirişte orta kesitteki eğilme gerilmesi ve uç
  sehimi teoriye göre %1; R3 köşe oturur; keskin köşe uyarı verir; basınçta tepki = basınç × alan; delik içi basınç denge
  denetiminden geçer.
- **Tarayıcı testi:** aç, yüzey seç, yük ver, çöz, sonuç, geri, Geçmiş'ten aç; iki tarafın birbirinin ekranında görünmediği.
- Hesap değiştiği için iş bitince bir kez Codex denetimi. README'ler (iki dil) ve fotoğraflar iş bitince güncellenir.

## Uygulayana kalan
Dosya içi adlar, ağ dosyasının biçimi, renk geçişleri, hareket süreleri (bugünkü ekranlarla aynı), testlerin bölünmesi.
