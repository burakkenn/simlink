[English](README.md) | **Türkçe**

<img src="assets/icon.png" width="96" alt="SimLink simgesi">

# SimLink

**ANSYS'te mühendislik dayanım simülasyonlarını otomatik çalıştıran ve sonuçları gerçek laboratuvar testleriyle
karşılaştıran bir masaüstü uygulaması.**

Mühendisler, bir parçanın yükü nasıl taşıdığını üretimden önce görmek için ANSYS gibi simülasyon programları kullanır.
Program her zaman bir yanıt verir, ama bu yanıt her zaman doğru değildir. Kontrol etmek, elle yapıldığında yavaş olan ve
kolayca atlanan birkaç ek adım gerektirir.

SimLink bu adımları her seferinde uygular. Ölçüleri ve malzemeyi girin; SimLink modeli kurar, ANSYS'te çözer, sonucu
varsa bilinen bir formülle ya da gerçek bir testle karşılaştırır ve sonuca güvenilmemesi gerektiğinde uyarır.

![Çentikli çelik numuneyle SimLink: simülasyon ve ölçüm kuvvet–uzama eğrileri ile von Mises gerilmesi](docs/img/app.tr.png)

*ANSYS'te çözülen ve yayımlanmış iki laboratuvar testiyle karşılaştırılan çentikli bir çelik numune. Düz çizgi: ANSYS;
kesikli çizgiler: testler. Bu görüntüde bazı paneller gizlenmiştir.*

### Kısaca

- **Gerçek testlere yakın:** üç çentikli çelik numunenin tepe kuvveti, test ortalamasından en fazla %4 farklı çıktı;
  bu testlere uydurmak için hiçbir şey ayarlanmadı.
- **Testten öğrenir:** metal numune kopmadan önce boyun vermeye başlayınca davranışı artık doğrudan hesaplanamaz.
  SimLink bu davranışı, simülasyonu testle örtüşene kadar tekrarlayarak bulur. İki alüminyum numunede hata %4,8'den
  %0,9'a ve %6,2'den %3,9'a düştü; ikincisi
  [yeterli değil olarak raporlandı](#ters-çözümle-malzeme-kalibrasyonu-al-6061-t651).
- **Çatlağın ne zaman başladığını tahmin eder:** bir çentik şeklinden alınan sınır, diğer ikisini %10'dan az hatayla
  öngördü.
- **Yapamadıklarını açıkça söyler:** bkz. [Sınırlamalar](#sınırlamalar).
- **350'den fazla otomatik test** hesapları ve arayüzü kapsar.

**Mühendislik konuları:** sonlu elemanlar analizi (ANSYS Mechanical APDL) · plastisite ve malzeme modelleme · ağ
yakınsaması · testlerle geçerleme

**Kullanılan teknolojiler:** Python (PyMAPDL, NumPy, SciPy, pandas, FastAPI) · Svelte / TypeScript · otomatik testler

**Hakkında:** İstanbul Teknik Üniversitesi (İTÜ) Metalurji ve Malzeme Mühendisliği öğrencisi
[Burak Can](https://github.com/burakkenn) tarafından geliştirilen kişisel bir proje. Mühendislik gereksinimlerini ben
belirledim ve sonuçları ben kontrol ettim; kod, yapay zekâ desteğiyle (Claude) yazıldı. Kardeş proje
[MaterialFit](https://github.com/burakkenn/materialfit/blob/main/README.tr.md), ham çekme testi verisini SimLink'in
kullandığı malzeme girdisine dönüştürür.

---

*Sayfanın geri kalanı teknik dokümantasyondur.*

**İçindekiler:** [Özellikler](#özellikler) · [Şablonlar](#analiz-şablonları) · [Geçerleme](#geçerleme-ve-doğrulama) ·
[Kurulum](#kurulum) · [Kullanım](#kullanım) · [Yöntemler](#yöntemler) · [Sınırlamalar](#sınırlamalar) ·
[Geliştirme](#geliştirme)

## Özellikler

- **Ağ yakınsaması:** ana sonuç %2'den az değişene kadar ağ adım adım sıklaştırılır.
- **Analitik kontrol:** el hesabı bulunan her durumda sonuç bu hesapla karşılaştırılır.
- **Testle karşılaştırma:** simülasyondan gelen çekme eğrileri, ölçülen eğriyle aynı grafikte çizilir.
- **Ters çözümle kalibrasyon:** çekme testinin doğrudan vermediği boyun verme sonrası pekleşme eğrisi, eğriler örtüşene
  kadar testin tekrar tekrar simüle edilmesiyle bulunur.
- **Çatlak başlangıcı** (kritik plastik gerinim), parametre taramaları, kontur görüntüleri, çalışma geçmişi ve PDF/Word
  raporları.
- **Türkçe ve İngilizce arayüz:** sağ üstteki TR / EN ile istenen anda, çözüm sürerken bile değiştirilir. Seçim
  hatırlanır. Raporlar ve kontur görüntüleri de aynı dili kullanır.

## Analiz şablonları

| Şablon | Model | Ana çıktı | Referans | Tolerans |
|---|---|---|---|---|
| Delikli plaka | Çeyrek simetri, PLANE183, düzlem gerilme, doğrusal elastik | K<sub>t,net</sub> | Heywood: 2 + (1 − d/W)³ | %3 |
| Çekme numunesi, yuvarlak | Eksenel simetrik PLANE183, çok doğrulu izotropik pekleşme (MISO), büyük şekil değiştirme | F<sub>max</sub>, kuvvet–uzama eğrisi | Elastik bölge: F = E·A₀·ΔL/L₀; ölçülen eğri | %2 |
| Çekme numunesi, yassı (ASTM E8 tipi) | 3B sekizde bir model, artırılmış gerinimli SOLID185, aynı plastisite ve yükleme | F<sub>max</sub>, kuvvet–uzama eğrisi | Elastik bölge: F = E·W·t·ΔL/L₀; ölçülen eğri | %2 |
| Çentikli yuvarlak çekme numunesi | Eksenel simetrik PLANE183, aynı plastisite | Kuvvet–uzama eğrisi, tepe kuvveti | Yüklenen çentikli testlerin ortalama tepe kuvveti | %5 |

Her şablonun "Model nasıl kuruldu?" kutusu modeli adım adım açıklar.

Çekme şablonlarının malzemesi *Malzeme* adımından
([MaterialFit](https://github.com/burakkenn/materialfit/blob/main/README.tr.md) analizi) gelir: ya ham çekme testi
dosyasından ya da hazır bir Workbench CSV tablosundan. Tabloda test eğrisi bulunmadığı için o durumda eğri
karşılaştırması yapılmaz.

## Geçerleme ve Doğrulama

Bu bölümdeki bütün sonuçlar gerçek ANSYS 2026 R1 çözümlerinden gelir. Sayılar, eğriler ve betikler
[validation/](validation/README.md) klasöründedir (İngilizce).

### Ters çözümle malzeme kalibrasyonu: Al 6061-T651

Boyun verme başladıktan sonra çekme numunesindeki gerilme durumu artık üniform değildir; bu yüzden pekleşme eğrisi
kuvvet ve uzamadan doğrudan hesaplanamaz. SimLink, MaterialFit'in tahmininden başlar ve simüle edilen test ölçülenle
örtüşene kadar tek bir parametreyi ayarlar. Bu yöntem, ölçülmüş iki yassı numunede denendi:

![Kalibrasyondan önceki ve sonraki hata ile her denemenin hatası](docs/img/al6061-calibration.tr.png)

| Numune | Önce | Sonra | Deneme | Süre | Sonuç |
|---|---|---|---|---|---|
| `T_020_E_2` | %4,8 | **%0,9** | 13 | 120 dk | Kabul edildi (%2 sınırının altında) |
| `T_020_A_1` | %6,2 | **%3,9** | 11 | 68 dk | **Kabul edilmedi**: daha iyi, ama %2 sınırının üstünde |

![Kalibrasyondan önce ve sonra ölçülen ve simüle edilen mühendislik eğrileri](docs/img/al6061-curves.tr.png)

*Noktalı çizgi: testin tepe kuvveti. Karşılaştırmada yalnızca tepeden sonra kopmaya kadar olan kısım kullanılır.*

- **Hata ölçüsü:** tepe kuvvetinden kopmanın hemen öncesine kadar, simüle edilen ve ölçülen mühendislik gerilmeleri
  arasındaki ortalama mutlak fark; ölçülen gerilmenin yüzdesi olarak.
- **Test verisi:** oda sıcaklığında Al 6061-T651 levha, ASTM E8 numunesi (12,7 × 3,175 mm kesit, 50,8 mm ölçü boyu),
  [Mendeley Data rd6jm9tyb6](https://doi.org/10.17632/rd6jm9tyb6.2), CC BY 4.0.
- **Model:** 3B sekizde bir model, büyük şekil değiştirme, 16 284 eleman. Tutucu genişliği veriyle birlikte
  verilmemiştir; 20 mm varsayıldı.
- **Bu neyi gösterir:** arama, uydurulduğu testi yeniden üreten bir pekleşme eğrisi bulur. Bu bir kalibrasyondur, başka
  bir testin öngörüsü değildir. İki numune de boyun verme sonrasında neredeyse aynı ve neredeyse yatay eğriyi verdi
  (yaklaşık 313–321 MPa).
- **`T_020_A_1`:** bu testin son kısmı büyük olasılıkla çatlamanın başlangıcını da içeriyor; modelde ise çatlama yok. Bu
  açıklama doğrulanmadı.
- **Yuvarlak numuneler:** kalibrasyon henüz gerçek bir yuvarlak numune testiyle denenmedi.

### Delikli plaka ve Heywood formülü

W = 50 mm, L = 200 mm, t = 5 mm:

| d/W | K<sub>t,net</sub>, ANSYS | K<sub>t,net</sub>, Heywood | Fark |
|---|---|---|---|
| 0,1 | 2,716 | 2,729 | −%0,5 |
| 0,2 | 2,516 | 2,512 | +%0,2 |
| 0,3 | 2,357 | 2,343 | +%0,6 |
| 0,4 | 2,245 | 2,216 | +%1,3 |
| 0,5 | 2,172 | 2,125 | +%2,2 |

![Delikli plaka: delik çapı taraması ve Heywood formülü](docs/img/plate-sweep.tr.png)

*Aynı beş durumun uygulamadaki görünümü.*

Fark d/W ile büyür. Heywood formülünün kendisi de büyük deliklerde zayıflayan bir yaklaşımdır.

### Çentikli AP50 çeliği ve testler

Üç çentik yarıçapı, her biri için iki test; kaynak: Kanvinde ve Deierlein, Blume Center Technical Report 145, Stanford
University (2004). Pekleşme tablosu aynı rapordan alındı; çentikli testlere hiçbir şey uydurulmadı.

![Üç çentik yarıçapı için kuvvet–uzama eğrileri](docs/img/ap50-notched.tr.png)

| Çentik yarıçapı | Tepe kuvveti, ANSYS | Tepe kuvveti, testler | Test ortalamasından fark |
|---|---|---|---|
| 1,52 mm | 27,49 kN | 27,58 / 27,67 kN | −%0,5 |
| 3,18 mm | 24,13 kN | 23,22 / 24,69 kN | +%0,8 |
| 6,35 mm | 21,87 kN | 19,93 / 22,20 kN | +%3,9 |

Test eğrileri **basılı grafiklerden gözle okundu** (yaklaşık %2 okuma hatası). r = 6,35 mm için iki test birbirinden
yaklaşık %11 farklıdır.

### Çatlak başlangıcı

Çatlağın, modeldeki en büyük plastik gerinim kritik bir ε<sub>f</sub> değerine ulaştığında başladığı varsayılır. ε<sub>f</sub>,
r = 3,18 mm testlerinden bulundu (0,337) ve ardından diğer iki çentiği **öngörmek** için kullanıldı:

| Çentik yarıçapı | Öngörülen çatlama uzaması | Testler | Test ortalamasından fark |
|---|---|---|---|
| 1,52 mm | 0,645 mm | 0,572–0,610 mm | +%9,3 |
| 6,35 mm | 1,177 mm | 1,27 mm (ikisi de) | −%7,3 |

Bu kaba bir ölçüttür. Gerilme üç eksenliliğini hesaba katmaz ve çentiklerde öngörülen çatlak **yeri** güvenilir
değildir.

### Diğer kontroller

| Kontrol | Sonuç |
|---|---|
| Yassı Al 6061 numunesi `T_020_A_1`, UTS'ye kadar olan eğri | Testten en büyük fark %0,14; UTS +%0,9. Malzeme aynı testten geldiği için bu, malzemeyi değil modeli sınar |
| Elastik kuvvet ve F = E·A·ΔL/L₀ (yuvarlak ve yassı) | %0,3 |
| Ağ: son iki ağ arasında ana çıktı | Plaka %0,4–1,3; çekme ve çentikli %0,1'in altında |
| Yanıtı bilinen simüle "testler" üzerinde ters çözümle kalibrasyon | Bilinen iki eğri de geri bulundu; boyun verme sonrası ortalama gerilme farkı %0,1'in altında |

![Yassı Al 6061 numunesinin ağ yakınsaması ve von Mises gerilmesi](docs/img/flat-mesh-contour.tr.png)

*Yassı Al 6061 numunesinin ağ yakınsaması ve von Mises gerilmesi, uygulamada göründüğü haliyle.*

Plaka analizini Workbench'te elle tekrarlamak için [adım adım rehbere](docs/elle-analiz-rehberi.md) bakın (Türkçe).

## Kurulum

### Gereksinimler

| | |
|---|---|
| İşletim sistemi | Windows 10/11 (yalnızca Windows'ta geliştirildi ve test edildi) |
| ANSYS | Mechanical APDL içeren yerel bir kurulum ve **size ait geçerli bir lisans**. Yalnızca 2026 R1 ile test edildi |
| Python | 3.14 |
| MaterialFit | SimLink'in yanına klonlanır (ücretsiz, aşağıya bakın) |
| Tarayıcı | Uygulama penceresi ve PDF raporları için Microsoft Edge; Edge yoksa uygulama varsayılan tarayıcıda açılır |
| Python paketleri | ansys-mapdl-core 0.74, numpy, scipy, pandas, openpyxl, matplotlib, pyvista, python-docx, FastAPI, uvicorn, psutil ([requirements.txt](requirements.txt)) |
| Gerekmeyenler | Node.js (derlenmiş arayüz depoda hazır) |

### ANSYS lisansı

SimLink hiçbir lisans, lisans sunucusu adresi ya da ANSYS dosyası içermez. Bilgisayarınızdaki ANSYS'i başlatır; ANSYS de
lisansını orada zaten nasıl ayarlandıysa öyle alır: makinedeki bir lisanstan, şirketin lisans sunucusundan ya da
üniversitenin lisans sunucusundan. **Mechanical APDL bilgisayarınızda açılıyorsa SimLink de onu başlatabilmelidir.**

- Lisans sunucunuza yalnızca VPN üzerinden erişiliyorsa önce VPN'e bağlanın.
- Uygulama İstanbul Teknik Üniversitesi (İTÜ) lisansıyla geliştirildi; bu yüzden arayüzdeki bazı iletilerde "İTÜ VPN"
  yazar. Başka bir lisans kullanıyorsanız bunu "lisans sunucunuza bağlantı" olarak okuyun. Programdaki hiçbir şey
  İTÜ'ye bağlı değildir.
- ANSYS Student sürümü denenmedi.
- ANSYS'i lisans koşullarınıza uygun kullanmak sizin sorumluluğunuzdadır.

### Kurulum adımları

İki depoyu da aynı klasöre klonlayın. PowerShell'de:

```powershell
git clone https://github.com/burakkenn/materialfit.git
git clone https://github.com/burakkenn/simlink.git
cd simlink
py -3.14 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python setup_env.py
```

`setup_env.py`, yandaki `materialfit` klasörünü bu ortamda içe aktarılabilir yapar; MaterialFit'i değiştirmez.

SimLink, `C:\Program Files\ANSYS Inc` altındaki en yeni ANSYS'i kullanır. Sizinki başka bir yerdeyse programın tam
yolunu verin (`nnn` yerine kendi sürümünüzü yazın) ve yeni bir terminal açın:

```powershell
setx SIMLINK_ANSYS_EXE "D:\ANSYS Inc\vnnn\ANSYS\bin\winx64\ANSYSnnn.exe"
```

### Başlatma

```powershell
.venv\Scripts\pythonw launcher.pyw
```

Uygulama kendi penceresinde açılır. Pencere kapatılınca yerel sunucu ve uygulamanın başlattığı ANSYS süreçleri durur.
Alternatif olarak `.\SimLink.bat` uygulamayı konsolla başlatır ve tarayıcıda http://127.0.0.1:8602 adresini açar.

### Arayüze ANSYS olmadan bakmak

Bir test modu, ANSYS'in yerine bir taklidini koyar. **Verdiği sayılar uydurmadır** ve yalnızca uygulamanın nasıl
çalıştığını görmeye yarar. Çalışmalar yine çalışma klasörüne yazıldığı için burada ayrı bir klasör belirtilir:

```powershell
$env:SIMLINK_FAKE_MAPDL = "1"
$env:SIMLINK_OUT_ROOT = "$env:TEMP\simlink-demo"
.venv\Scripts\python -m uvicorn webapi.main:app --port 8651
```

Ardından http://127.0.0.1:8651 adresini açın.

## Kullanım

Uygulama Türkçe açılır; İngilizce için sağ üstteki **EN** düğmesine tıklayın.

1. Üstten **bir şablon seçin**: *Delikli plaka*, *Çekme numunesi* (yuvarlak ya da yassı) veya *Çentikli çekme*.
2. **Malzemeyi yükleyin** (çekme şablonları), *Malzeme* adımında: ham test dosyası ya da E ve ν elle girilen hazır bir
   Workbench CSV tablosu. Numune ölçüleri bir kez orada girilir (A₀ ve L₀ dosyadan gelebilir); *Simülasyona geç →*
   bunları modele doldurur, testte olmayan değerler işaretlenir.
3. **Ölçüleri girin.** Parametre çalışması yapmak için taranacak en fazla iki parametre seçin.
4. ***Çöz* düğmesine basın.** Çözüm arka planda çalışır; biten durumlar hemen görünür. *Durdur*, çözülmekte olan durum
   bitince çalışmayı durdurur. Bir plaka durumu saniyeler, yuvarlak numune yaklaşık bir dakika, 3B yassı numune 10–20
   dakika sürer.
5. Eğriyi, altındaki tabloyu, ağ yakınsamasını ve kontur görüntülerini **kontrol edin**. *Klasörü aç*,
   çalışmanın dosyalarını gösterir.
6. **İsteğe bağlı:** ağı bir adım daha sıklaştırın, boyun verme sonrası pekleşme eğrisini kalibre edin, çatlak
   başlangıcını bulun ya da PDF/Word raporu kaydedin. *Geçmiş*, önceki çalışmaları yeniden açar ve eğrilerini üst üste
   çizer.

Yassı/yuvarlak seçimi için: Malzeme adımındaki ayar **test** numunesinin, geometri kartındaki ayar **modelin** şeklidir.
Test değişince model onu izler; tersi geçerli değildir.

### Sonuçları okumak

| Durum | Anlamı |
|---|---|
| tamam | Çözüldü |
| geçersiz | Geçersiz girdi (örneğin plakadan geniş delik); ANSYS'e gönderilmedi |
| hata | Bu durum çözülemedi; diğer durumlar etkilenmez. ANSYS'in kendisi kapandıysa kalan durumlar da çözülemez |
| yakınsamadı | Çözücü sona ulaşamadı; eğrinin çözülen kısmı saklanır |

| Uyarı | Anlamı | Ne yapmalı |
|---|---|---|
| ağ yetersiz | Ana çıktı son sıklaştırmada hâlâ %2'den fazla değişti | Bu sonuca güvenmeyin |
| yerel değerler yakınsamadı | Kuvvet oturdu, ama en büyük gerilme ya da plastik gerinim hâlâ %2'den fazla değişiyor | Yerel değerleri kullanmadan önce ağı bir kez daha sıklaştırın |
| referanstan sapma | Sonuç referanstan toleransın izin verdiğinden fazla farklı | Önce formülün orada geçerli olup olmadığını, sonra modeli kontrol edin |

Her çalışma `Documents\SimLink\runs\<date-time>_<template>` klasörüne kaydedilir:

| Dosya | İçerik |
|---|---|
| `inputs.json`, `results.csv` | Girdiler; her durum için bir satır |
| `case_XXX_curve.csv`, `case_XXX_<type>.png` | Eğriler; von Mises, plastik gerinim ve yer değiştirme görüntüleri (`…_en.png`: İngilizce etiketli) |
| `ag_gecmisi.csv` | Ağ geçmişi: her ağın eleman sayısı, ana değeri ve yerel değerleri |
| `ters_cozum/` | Ters çözümle kalibrasyon: bütün denemeler (`denemeler.csv`) ve bulunan eğri (`egri.csv`) |

## Yöntemler

**Ağ yakınsaması.** Her durum önce kaba bir ağda çözülür, ardından ana çıktı (K<sub>t</sub>, F<sub>max</sub> ya da tepe kuvveti) %2'den az
değişene kadar ağ sıklaştırılır; en fazla dört ağ denenir. Çekme şablonları, tepe kuvvetindeki en büyük von Mises
gerilmesini ve plastik gerinimi de izler; bunlar kuvvetten daha geç oturur. Biri hâlâ %2'den fazla değişiyorsa uygulama
bunu belirtir ve süre tahminiyle birlikte, altıncı ağa kadar ek sıklaştırma önerir. Önceki sonuçlar saklanır. Üç veya
daha fazla ağ varsa sonsuz ince ağdaki değer Richardson ekstrapolasyonuyla tahmin edilir.

**Ters çözümle kalibrasyon.** Boyun vermeye kadar olan eğri testten gelir ve değiştirilmez. Tek bir parametre,
MaterialFit'in boyun verme sonrası tahminini yukarı ya da aşağı eğer; sınırlı aralıkta yapılan bir arama, parametre
bulunana kadar her denemede (en fazla 40) numuneyi çözer. Ortalama fark %2'nin altındaysa uyum kabul edilir. Önce
MaterialFit'in kendi eğrisi çözülür ve ondan daha kötü bir eğri hiçbir zaman önerilmez. Tepe kuvvetinden sonra da veri
içeren bir test gerektirir; yuvarlak numunelerde yaklaşık 10–20 dakika, yassı numunelerde 1–2 saat sürer.

**Çatlak başlangıcı.** ε<sub>f</sub>, ya testin kopma uzamasına kadar çekilen bir çözümden okunur ya da elle girilir.

## Sınırlamalar

- Dört sabit şablon vardır. Geometri kodda kurulur; CAD dosyaları içe aktarılamaz.
- Yalnızca çatlak başlangıcı tahmin edilir. Çatlak ilerlemesi ve kopmadaki kuvvet düşüşü modellenmez.
- Aynı anda tek çözüm çalışır.
- Ağ yalnızca ana çıktı için otomatik sıklaştırılır; yerel değerler elle ek sıklaştırma gerektirebilir.
- Ters çözümle kalibrasyon, tek bir alaşımın iki gerçek yassı numunesinde denendi ve bunlardan biri kabul sınırına
  ulaşamadı.
- Yalnızca Windows.

## Geliştirme

```
simlink/          hesaplar ve ANSYS modelleri
  session.py      ANSYS'i bulur ve başlatır
  runner.py       durumları çözer, ağ yakınsaması, referans kontrolü, çalışma klasörünü yazar
  meshstats.py    ağlar arası değişim, Richardson ekstrapolasyonu, süre tahmini
  calibrate.py    boyun verme sonrası eğrinin ters çözümle kalibrasyonu
  fracture.py     çatlak başlangıcı
  compare.py      çentikli test eğrilerini okur
  specimen.py     model ölçülerini test numunesinden doldurur
  sweep.py        parametre ızgarası (en fazla iki parametre)
  references.py   el hesapları
  materials.py    MaterialFit bağlantısı
  history.py      önceki çalışmaları yeniden açar
  pictures.py     kontur görüntüleri (PyVista)
  report.py       PDF/Word raporu
  i18n.py         i18n/en.json içindeki İngilizce metinler
  cleanup.py      geride kalan ANSYS süreçlerini kapatır
  templates/      plate.py, tensile.py, flat.py, notched.py
webapi/           FastAPI sunucusu ve arka plan işleri (fake.py: testler için ANSYS taklidi)
web/              Svelte 5 arayüzü; dist/ derlenmiş sürümdür
i18n/en.json      uygulamadaki her Türkçe metnin İngilizcesi
validation/       geçerleme bölümünün dayandığı veriler ve betikler
launcher.pyw      masaüstü penceresi
```

Sunucu paketinin adı `webapi`'dir, çünkü Python yolunda bulunan MaterialFit'te zaten bir `server` paketi vardır.

Testler (ANSYS gerekmez; ANSYS testleri atlanır). Uçtan uca testten önce arayüzü derleyin; bu test Edge kullanır:

```powershell
.venv\Scripts\pytest -q
npm --prefix web install
npm --prefix web test
npm --prefix web run build
npm --prefix web run e2e
```

Gerçek ANSYS ile testler:

```powershell
$env:SIMLINK_MAPDL = "1"; .venv\Scripts\pytest -m mapdl
```

ANSYS taklidiyle geliştirme sunucusu (iki terminal):

```powershell
$env:SIMLINK_FAKE_MAPDL = "1"; .venv\Scripts\python -m uvicorn webapi.main:app --port 8651
npm --prefix web run dev
```

`web/` içinde bir değişiklikten sonra `npm --prefix web run build` çalıştırın ve `web/dist/` klasörünü commit'leyin.
`docs/` içindeki tasarım notları Türkçedir.

### Dokümantasyon

Bu sayfanın İngilizcesi (`README.md`, varsayılan) ve Türkçesi (`README.tr.md`) vardır. İkisini aynı commit'te
değiştirin. Bölümleri, tabloları, sayıları, komutları veya görselleri artık eşleşmiyorsa ya da bir bağlantı veya görsel
eksikse `tests/test_readme.py` hata verir. Yazı içeren görseller çift olarak tutulur: `name.png` (İngilizce) ve
`name.tr.png` (Türkçe).

### Diller

Arayüzün, iletilerin, raporların ve görüntülerin bütün metinleri tek dosyadadır: `i18n/en.json`. Türkçe metin anahtar,
İngilizce metin değerdir. Yeni bir metin eklemek için metni kodda Türkçe yazın (arayüzde `t('…')`, sunucu iletilerinde
düz metin) ve İngilizce satırını bu dosyaya ekleyin. Çeviri eksikse testler hata verir ve metni belirtir. Cümle içindeki
değerler `{name}` biçiminde yazılır. Çeviri yalnızca metin gösterilirken yapılır; bu yüzden hesaplar, birimler, çalışma
dosyaları ve dosya okuma dilden etkilenmez.
