[English](README.md) | **Türkçe**

<img src="assets/icon.png" width="96" alt="SimLink simgesi">

# SimLink

**Laboratuvar test verisini malzeme verisine dönüştüren, bu malzemeyle parçaları ANSYS'te simüle eden ve sonuçları gerçek
testlerle karşılaştıran bir masaüstü uygulaması.**

Mühendisler, bir parçanın yükü nasıl taşıdığını üretimden önce görmek için ANSYS gibi simülasyon programları kullanır.
Simülasyonun doğru sonuç vermesi için malzemenin gerçek davranışını bilmesi gerekir: ne kadar rijit olduğunu, ne zaman
kalıcı olarak şekil değiştirmeye başladığını, ne zaman koptuğunu. Bu bilgi *çekme testinden* gelir: bir makine metal
numuneyi kopana kadar çeker ve binlerce ham sayı kaydeder. Bu sayıları simülasyon girdisine çevirmek çoğunlukla elle
yapılan bir hesap tablosu işidir ve küçük bir hata kolayca gözden kaçar. Simülasyon da her zaman bir yanıt verir, ama bu
yanıt her zaman doğru değildir; kontrol etmek, elle yapıldığında yavaş olan ve kolayca atlanan birkaç ek adım gerektirir.

SimLink bu işi iki adımda yapar:

1. **Malzeme.** Test makinesinden çıkan dosyayı bırakın ve sonucu grafik üzerinde kontrol edin. SimLink malzeme
   özelliklerini ve ANSYS'in ihtiyaç duyduğu tabloyu hesaplar. Bu adım ANSYS olmadan çalışır.
2. **Simülasyon.** Hazır bir numune seçip ölçülerini girin ya da kendi parçanızı STEP dosyasından açıp nereden tutulduğunu
   ve yüklendiğini üzerinde gösterin. SimLink modeli kurar, ANSYS'te çözer, sonucu varsa bilinen bir formülle ya da gerçek
   bir testle karşılaştırır ve sonuca güvenilmemesi gerektiğinde uyarır.

![Ölçülmüş bir alüminyum testiyle Malzeme adımı: gerilme–gerinim eğrisi ve hesaplanan malzeme özellikleri](docs/img/material/screenshot.tr.png)

*1. adım, Malzeme. Gerçek bir alüminyum testi (Al 6061-T651): ölçülen eğri ve bu eğriden hesaplanan malzeme özellikleri.*

![Çentikli çelik numuneyle Simülasyon adımı: simülasyon ve ölçüm kuvvet–uzama eğrileri ile von Mises gerilmesi](docs/img/app.tr.png)

*2. adım, Simülasyon. ANSYS'te çözülen ve yayımlanmış iki laboratuvar testiyle karşılaştırılan çentikli bir çelik numune.
Kalın çizgi: ANSYS; kesikli çizgiler: testler. Numunenin üzerindeki renkler von Mises gerilmesidir.*

![Simülasyon adımında kendi parçanız: STEP dosyasından açılan bir braket, üzerinde von Mises gerilmesi, karar cümlesi ve güvenlik katsayısı](docs/img/part.tr.png)

*Kendi parçanızla 2. adım. STEP dosyasından açılan, dik plakasının arkasından tutulan ve öbür plakanın deliğinden yüklenen
bir braket ANSYS'te çözüldü. Şekil değişimi görünsün diye büyütülmüştür.*

### Kısaca

- **Malzeme verisi gerçek laboratuvar sonuçlarıyla karşılaştırıldı:** çelik ve bakır alaşımları üzerinde yayımlanmış 23
  test. Laboratuvar değerlerinden medyan fark: rijitlikte %0,6, akma dayanımında %0,2, çekme dayanımında %0,04. İyi
  *çalışmadığı* durumlar da [ayrıca listelendi](#zayıf-kaldığı-durumlar).
- **Simülasyonlar gerçek testlere yakın:** üç çentikli çelik numunenin tepe kuvveti, test ortalamasından en fazla %4
  farklı çıktı; bu testlere uydurmak için hiçbir şey ayarlanmadı.
- **Testten öğrenir:** metal numune kopmadan önce boyun vermeye başlayınca davranışı artık doğrudan hesaplanamaz.
  SimLink bu davranışı, simülasyonu testle örtüşene kadar tekrarlayarak bulur. İki alüminyum numunede hata %4,8'den
  %0,9'a ve %6,2'den %3,9'a düştü; ikincisi
  [yeterli değil olarak raporlandı](#ters-çözümle-malzeme-kalibrasyonu-al-6061-t651).
- **Kendi parçanızı açar:** herhangi bir CAD programından gelen STEP dosyası. Parçanın dayanıp dayanmadığını söyler;
  ince bir parça akmadan önce burkulacaksa uyarır, keskin köşede ya da sabit kenardaki gerilmeye güvenilemiyorsa bunu da
  belirtir.
- **Çatlağın ne zaman başladığını tahmin eder:** bir çentik şeklinden alınan sınır, diğer ikisini %10'dan az hatayla
  öngördü.
- **Gerçek makine dosyalarını okur:** farklı birimler, diller ve sütun düzenleri; aynı anda en fazla 30 tekrar testi.
- **Sessizce tahmin etmek yerine uyarır:** sonucun ne kadar belirsiz olduğunu gösterir ve tahmini değerleri tahmin
  olarak işaretler. Yapamadıkları [Sınırlamalar](#sınırlamalar) bölümünde yazar.
- **1600'den fazla otomatik test** hesapları ve arayüzü kapsar.

**Mühendislik konuları:** malzeme mekaniği · çekme testi (ISO 6892-1) · plastisite ve pekleşme modelleri · sonlu elemanlar
analizi (ANSYS Mechanical APDL) · ağ yakınsaması · testlerle geçerleme

**Kullanılan teknolojiler:** Python (PyMAPDL, NumPy, SciPy, pandas, FastAPI) · Svelte / TypeScript · otomatik testler

**Hakkında:** İstanbul Teknik Üniversitesi (İTÜ) Metalurji ve Malzeme Mühendisliği öğrencisi
[Burak Can](https://github.com/burakkenn) tarafından geliştirilen kişisel bir proje. Mühendislik gereksinimlerini ben
belirledim ve sonuçları ben kontrol ettim; kod, yapay zekâ desteğiyle (Claude) yazıldı.

---

*Sayfanın geri kalanı teknik dokümantasyondur.*

**İçindekiler:** [Özellikler](#özellikler) · [Şablonlar](#analiz-şablonları) · [Geçerleme](#geçerleme-ve-doğrulama) ·
[Kurulum](#kurulum) · [Kullanım](#kullanım) · [Yöntemler](#yöntemler) · [Sınırlamalar](#sınırlamalar) ·
[Geliştirme](#geliştirme)

## Özellikler

### 1. adım: Malzeme

| Girdi | Çıktı |
|---|---|
| Kuvvet–uzama veya gerilme–gerinim verisi içeren CSV, TXT, Excel ya da `.lis` dosyaları | E, R<sub>p0,2</sub>, üst/alt akma, UTS (çekme dayanımı), üniform uzama ve kopma uzaması |
| Tek test ya da aynı malzemenin en fazla 30 tekrar testi | Gerçek gerilme–gerinim eğrisi, R² değerleriyle Hollomon ve Ludwik uyarlamaları |
| İsteğe bağlı: bilinen E, kesit daralması Z, numune ölçüleri | Simülasyon adımı için çok doğrulu izotropik pekleşme tablosu; Workbench CSV ve APDL `TB,PLAS,,,,MISO` olarak da |

- **Elastisite modülü** otomatik bulunur; hesap aralığı elle kaydırılabilir. E ve R<sub>p0,2</sub>, aralık biraz kaydırıldığında ne
  kadar değiştiklerini gösteren bir ± payıyla verilir; E'nin payında 1. sınıf ekstensometrenin %1'i de vardır. E'si bilinen
  2700 yapay, gürültülü testin 100'de 95'inde hata %4,8'in içinde, ± payı 100 testin 97'sinde gerçek E'yi içine alıyor.
  Baştan sona yanlış ölçülmüş bir uzama bu paydan anlaşılmaz.
- **Akma:** %0,2 ofset yöntemi; belirgin akma varsa ayrıca üst ve alt akma.
- **Sabit E:** E biliniyorsa (el kitabı, ekstensometreli test, modal test) girilebilir; R<sub>p0,2</sub> ve ANSYS tablosu bu
  değeri kullanır.
- **Boyun verme sonrasına uzatma (tahmin):** UTS'den sonra çekme testi yerel gerilmeyi artık doğrudan vermez; bu yüzden
  eğri [bir formülle uzatılır](#yöntemler).
- **Gerçek makine dosyaları:** kN veya N, yüzde ya da oran olarak gerinim, birim satırları, Türkçe/Almanca başlıklar ve
  ondalık virgül, tek dosyada birden fazla numune, boşaltma–yeniden yükleme döngüleri ve kopmadan önce çıkarılmış
  ekstensometre (eğri travers sütunuyla sürdürülür).
- **Tekrar testleri:** saçılma bandıyla birlikte ortalama ± standart sapma; tek tek numuneler hariç tutulabilir.
- **Hazır tablolar:** test yerine bir Workbench pekleşme tablosu (CSV) yüklenebilir.
- Excel'e özet aktarımı ve son çalışmalar listesi.

### 2. adım: Simülasyon

- **Ağ yakınsaması:** ana sonuç %2'den az değişene kadar ağ adım adım sıklaştırılır.
- **Analitik kontrol:** el hesabı bulunan her durumda sonuç bu hesapla karşılaştırılır.
- **Testle karşılaştırma:** simülasyondan gelen çekme eğrileri, ölçülen eğriyle aynı grafikte çizilir.
- **Ters çözümle kalibrasyon:** çekme testinin doğrudan vermediği boyun verme sonrası pekleşme eğrisi, eğriler örtüşene
  kadar testin tekrar tekrar simüle edilmesiyle bulunur.
- **Sonuç numunenin üzerinde:** gerilme, plastik gerinim ve yer değiştirme 3B numunenin üzerinde renkle gösterilir; bir
  kaydırıcı çözüm boyunca ilerler.
- **Kendi parçanız:** STEP dosyasını açın, parçanın tutulduğu ve yüklendiği yüzeylere dokunun; gerilmeyi, yer
  değiştirmeyi ve güvenlik katsayısını parçanın üzerinde görün. Parçanın kendi ağırlığı da hesaba katılabilir; sonuç
  PDF/Word raporu olarak kaydedilebilir.
- **Kendi parçanıza başka ölçüler:** delik ve mil çaplarını, yuvarlatma yarıçaplarını değiştirin, düz yüzeyleri kaydırın,
  keskin kenarları yuvarlatın; CAD programına dönmek gerekmez, ekrandaki parça hemen değişir. Yeni hâli STEP olarak
  kaydedilebilir.
- **Kendi parçanızda ölçü aralığı:** bir ölçüyü tek seferde en çok 20 değerde çözün (örneğin deliği 5'ten 15 mm'ye kadar);
  gerilmeyi, yer değiştirmeyi, güvenlik katsayısını ve kütleyi grafikte ve tabloda karşılaştırın.
- **Montajlar:** STEP dosyasında 30'a kadar parça olabilir. Her birinin malzemesi ayrı seçilir; birbirine değen
  parçaları SimLink kendisi bulur, her bağlantı yapışık ya da ayrılabilir olur. Sonuç, her parçanın gerilmesini ve
  güvenlik katsayısını gösterir.
- **Canlı dene:** kendi parçanız çözüldükten sonra yükün yönünü parçanın üstünde elinizle çevirin, yükü ve malzemeyi
  değiştirin; renkler, gerilme ve güvenlik katsayısı anında değişir. En kötü ve en dayanıklı yönü de bulur.
- **Kırık dedektifi:** elinizdeki parça kırıldıysa kırılan yere dokunun; hangi yönden gelen yükün parçayı tam orada en çok
  çektiğini, akmanın hangi yükte başladığını ve çatlağın hangi doğrultuda açılmasının beklendiğini gösterir.
- **Parça doktoru:** kendi parçanızda küçük değişiklikler dener (daha yumuşak bir köşe, daha kalın ya da ince bir duvar,
  daha kısa bir uç, daha küçük bir delik), her birini ANSYS'te çözer; hangisinin parçayı güçlendirdiğini, hangisinin
  hafiflettiğini gösterir. Eski ve yeni şekil, ölçüleriyle yan yana durur.
- **1000 parça:** gerçekte hiçbir parça ötekinin aynısı değildir. Malzemenin, yükün ve ölçülerin ne kadar değişebileceğini
  söyleyin, parçanızdan 1000 tanesini yan yana görün: kaçı dayanmıyor (kalıcı şekil değiştiriyor), buna en çok hangi fark yol açıyor ve hangi yükte
  1000 parçadan yalnız 1'i dayanmıyor.
- **Akmadan sonrası:** kendi parçanızda gerilme akmayı aşarsa ikinci bir hesap, parçanın nerede kalıcı şekil
  değiştirdiğini, yük kalkınca ne kadar eğri kaldığını ve yükün kaç katını taşıyabildiğini
  gösterir (en çok 4 katına kadar aranır).
- **Çatlak başlangıcı** (kritik plastik gerinim), parametre taramaları, kontur görüntüleri, çalışma geçmişi ve PDF/Word
  raporları.

### İki adımda da

- **Tek malzeme:** simülasyon malzemesini Malzeme adımından alır. Orada yapılan bir değişiklik (E aralığı, sabit E,
  birkaç testin ortalaması) yeniden yükleme yapmadan simülasyona geçer. Tek istisna: ters çözümle kalibrasyondan sonra
  *Bu eğriyi kullan* derseniz, çekme ve çentikli çekme simülasyonları malzeme değişene kadar o eğriyi kullanır; Malzeme
  adımı kendi eğrisini göstermeye devam eder.
- **Türkçe ve İngilizce arayüz:** sağ üstteki TR / EN ile istenen anda, çözüm sürerken bile değiştirilir. Açık çalışma
  olduğu gibi kalır ve seçim hatırlanır. Excel özeti, raporlar ve kontur görüntüleri de aynı dili kullanır.
- **Yardımcı:** sağ alttaki düğmeyle açılan bir yapay zekâ. Açık ekranla ilgili soruları yanıtlar; "delikleri değiştirmeden
  hafiflet" ya da "bu kola 200 kilo asacağım" gibi isteklerden bir plan, yük ya da malzeme önerir. Siz düğmesine basmadan
  hiçbir şeyi değiştirmez. ChatGPT aboneliğinizle ya da bilgisayarınızdaki Claude Code ile çalışır; kapatılabilir.
- Hesapların hepsi yerel bilgisayarda yapılır. İnternete yalnızca Yardımcı'ya sorduğunuzda bir şey gönderilir. Uygulama, son
  kaldığınız adımda ve son malzeme yüklü olarak açılır.

## Analiz şablonları

| Şablon | Model | Ana çıktı | Referans | Tolerans |
|---|---|---|---|---|
| Delikli plaka | Çeyrek simetri, PLANE183, düzlem gerilme, doğrusal elastik | K<sub>t,net</sub> | Heywood: 2 + (1 − d/W)³ | %3 |
| Çekme numunesi, yuvarlak | Eksenel simetrik PLANE183, çok doğrulu izotropik pekleşme (MISO), büyük şekil değiştirme | F<sub>max</sub>, kuvvet–uzama eğrisi | Elastik bölge: F = E·A₀·ΔL/L₀; ölçülen eğri | %2 |
| Çekme numunesi, yassı (ASTM E8 tipi) | 3B sekizde bir model, artırılmış gerinimli SOLID185, aynı plastisite ve yükleme | F<sub>max</sub>, kuvvet–uzama eğrisi | Elastik bölge: F = E·W·t·ΔL/L₀; ölçülen eğri | %2 |
| Çentikli yuvarlak çekme numunesi | Eksenel simetrik PLANE183, aynı plastisite | Kuvvet–uzama eğrisi, tepe kuvveti | Yüklenen çentikli testlerin ortalama tepe kuvveti | %5 |
| Kendi parçanız (STEP dosyası) | 3B, SOLID187 (ikinci dereceden dört yüzlü), doğrusal elastik, ağı Gmsh örer; istenirse akmadan sonrası, küçük yer değiştirmeli elastik–plastik | Sabit yüzeylerden uzaktaki en büyük von Mises gerilmesi, yer değiştirme, burkulduğu yük; akmadan sonrasında ayrıca plastik gerinim, kalan eğilme ve taşıma payı | Yok; tepki kuvvetleri yüke eşit olmalıdır | %0,1 |

*Diğer ölçüler* altındaki *Model nasıl kuruldu?* bölümü her şablonun modelini adım adım açıklar.

Çekme ve çentikli çekme şablonları malzemeyi Malzeme adımından alır: ya bir çekme testinden ya da hazır bir Workbench
tablosundan. Tabloda test eğrisi bulunmadığı için o durumda çekme numunesinin karşılaştırılacağı bir eğri olmaz. Çentikli
numunenin testleri Simülasyon adımında yüklenir. Plaka doğrusal elastiktir; E ve ν için kendi kutuları vardır. Malzeme
yüklüyse bu kutular Malzeme adımından dolar ve değiştirilebilir. Kendi parçanızın bir malzeme sayfası vardır: yüklü
çekme testi, 16 hazır malzeme (çelik, alüminyum, titanyum ve diğerleri) ya da elle yazılan değerler. Sayfa, hazır
malzemenin değerlerinin hangi hâline ait olduğunu, akma gerilmesinin en düşük değer mi tipik değer mi olduğunu ve
nereden geldiğini yazar.

## Geçerleme ve Doğrulama

### Malzeme adımının kontrolleri

#### Laboratuvarın bildirdiği değerlerle karşılaştırma

Analiz, yazarlarının E, akma dayanımı ve UTS değerlerini de bildirdiği yayımlanmış makine dosyaları üzerinde
çalıştırıldı.

![Her numune için laboratuvar değerlerinden mutlak fark](docs/img/material/validation-errors.tr.png)

| Büyüklük | Karşılaştırma sayısı | Medyan \|fark\| | En büyük \|fark\| | Referans değerler |
|---|---|---|---|---|
| Elastisite modülü E | 23 | **%0,6** | %18 (Cu `B_02`) | S355 (3) + bakır alaşımları (20) |
| Akma dayanımı R<sub>p0,2</sub> | 20 | **%0,2** | %11 (Cu `B_02`) | bakır alaşımları (20) |
| UTS | 23 | **%0,04** | %0,2 | S355 (3) + bakır alaşımları (20) |

**Bu sayılar nasıl okunmalı**

- İki taraf da aynı ham eğriden yola çıkar; yani burada sınanan, analiz yöntemidir. Bu, malzemenin bağımsız bir ölçümü
  değildir.
- Otomatik E aralığı kısmen bu dosyalara bakılarak seçildi; dolayısıyla bu dosyalar kör test sayılmaz.
- 23 hesabın hepsi tam eğriyi kullanır: ekstensometre verisi, ekstensometre çıkarıldıktan sonra travers sütunuyla
  sürdürülür. Yalnızca ekstensometre sütunu kullanılırsa tepe kuvveti veride yer almaz ve UTS %6–48 düşük çıkar;
  uygulama bu konuda uyarır.
- S355 için laboratuvar R<sub>p0,2</sub> yerine üst akma dayanımını bildiriyor; bu yüzden S355 akma satırında yok.

#### Veri setleri

| Veri seti | Kullanım amacı | Sonuç |
|---|---|---|
| S355 çeliği, 3 numune ([Zenodo 6778336](https://doi.org/10.5281/zenodo.6778336)) | Laboratuvarla karşılaştırma | Yukarıdaki tabloda |
| KupferDigital döküm bakır alaşımları, 20 numune ([Zenodo 10820299](https://doi.org/10.5281/zenodo.10820299)) | Laboratuvarla karşılaştırma | Yukarıdaki tabloda |
| Polimer, tek dosyada 5 numune ([Zenodo 11393042](https://doi.org/10.5281/zenodo.11393042)) | Dosya okuma | UTS dosyadakiyle aynı (39,8–40,1 MPa). **E fazla yüksek** (aşağıya bakın) |
| 9 boşaltma döngülü bakır ([Zenodo 17486793](https://doi.org/10.5281/zenodo.17486793)) | Dosya okuma | E 123 GPa, bakır için makul; karşılaştırılacak laboratuvar değeri yok |
| 25 °C ve 300 °C'de Eurofer97 ([Zenodo 21239964](https://doi.org/10.5281/zenodo.21239964)) | Dosya okuma | Dayanım değerleri okunuyor; **E kullanılamaz** (aşağıya bakın) |
| Al 6061-T651, 19 numune ([Mendeley rd6jm9tyb6](https://doi.org/10.17632/rd6jm9tyb6.2)) | El kitabı değerlerine göre makullük | E 55–71 GPa, ortalama 64 (el kitabı 68,9); R<sub>p0,2</sub> 240–302 MPa (276); UTS 266–331 MPa (310) |
| QP1000 çeliği, 3 yön ([Zenodo 14609769](https://doi.org/10.5281/zenodo.14609769)) | Makullük | E 201–206 GPa; R<sub>p0,2</sub> 735–775 MPa; UTS 1077–1085 MPa |

Sayfadaki ilk görüntü, setindeki daha temiz eğrilerden biri olan Al 6061-T651 numunesi `T_020_I_1`'i gösterir.

Veri setleri CC BY 4.0 lisansıyla yayımlanmıştır. Ham dosyalar bu depoda tutulmaz.

#### Zayıf kaldığı durumlar

| Durum | Ne oluyor | Ne yardımcı olur |
|---|---|---|
| Bakır alaşımı CuZn21Si3P (`B_01`, `B_02`) | Eğri baştan itibaren bükülüyor: E 104–106 yerine 86 GPa çıkıyor, bu yüzden R<sub>p0,2</sub> %11 fazla yüksek | Laboratuvarın E değeri girildiğinde R<sub>p0,2</sub> 334 ve 351 MPa (laboratuvar: 334 ve 352) |
| Al 6061-T651 | E yaklaşık 5 GPa (bir standart sapma) saçılıyor ve ortalaması el kitabı değerinin %7 altında; gerinim (DIC) sinyali gürültülü | Bilinen bir E girmek |
| Yalnızca travers uzaması (S355) | Makine de esnediği için E, 196–199 yerine yaklaşık 7 GPa çıkıyor; uygulama uyarıyor | Bilinen bir E girmek ya da ekstensometre verisi kullanmak |
| Eurofer97 | İlk ~170 MPa boyunca gerinim artmıyor; bu yüzden E 115 GPa (25 °C) ve 31 GPa (300 °C) çıkıyor | Bilinen bir E girmek |
| Polimerler | E 3,1–8,2 GPa; dosyada bildirilen 1,1–2,1 GPa. Polimerler için ISO 527 gerinim aralığı gerekir | Kapsam dışı: uygulama metaller içindir |

#### Yanıtı bilinen verilerle doğrulama

Parametreleri bilinen yapay eğriler (E = 200 GPa, Ludwik σ₀ = 300 MPa, K = 600 MPa, n = 0,4), gürültü ve çene kayması
eklenmiş halleriyle birlikte otomatik testlerin parçasıdır; parametreler %1–5 içinde geri bulunur.

Ayrıntılar, numune bazında sonuçlar ve betikler (İngilizce):
[validation/material/robust](validation/material/robust/README.md) (laboratuvarla karşılaştırma) ve
[validation/material](validation/material/README.md) (el kitabıyla karşılaştırma). Eğrinin boyun verme sonrası kısmı
ayrıca, test ANSYS'te simüle edilerek kontrol edilir (sonraki bölüm).

### Simülasyon adımının kontrolleri

Bu bölümdeki bütün sonuçlar gerçek ANSYS 2026 R1 çözümlerinden gelir. Sayılar, eğriler ve betikler
[validation/](validation/README.md) klasöründedir (İngilizce).

#### Ters çözümle malzeme kalibrasyonu: Al 6061-T651

Boyun verme başladıktan sonra çekme numunesindeki gerilme durumu artık üniform değildir; bu yüzden pekleşme eğrisi
kuvvet ve uzamadan doğrudan hesaplanamaz. SimLink, Malzeme adımının tahmininden başlar ve simüle edilen test ölçülenle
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

#### Delikli plaka: kesin çözüm ve Heywood formülü

W = 50 mm, L = 200 mm, t = 5 mm:

| d/W | K<sub>t,net</sub>, ANSYS | Kesin çözüm | Fark | Heywood | Fark |
|---|---|---|---|---|---|
| 0,1 | 2,731 | 2,733 | −%0,05 | 2,729 | +%0,1 |
| 0,2 | 2,519 | 2,522 | −%0,11 | 2,512 | +%0,3 |
| 0,3 | 2,361 | 2,362 | −%0,06 | 2,343 | +%0,8 |
| 0,4 | 2,247 | 2,248 | −%0,04 | 2,216 | +%1,4 |
| 0,5 | 2,173 | 2,173 | −%0,03 | 2,125 | +%2,2 |

![Delikli plaka: delik çapı taraması ve Heywood formülü](docs/img/plate-sweep.tr.png)

*Aynı beş durumun uygulamadaki görünümü: Heywood eğrisi ve beş nokta. Plakanın üzerinde ilk durumun
(d = 5 mm) von Mises gerilmesi görünür.*

Kesin çözüm, düzlem elastisite denklemlerinin plakanın kenarlarına oturtulmuş seri çözümüdür (`validation/random/howland.py`).
Heywood ile fark d/W ile büyür, çünkü formül büyük deliklerde zayıflayan bir yaklaşımdır.

#### Çentikli AP50 çeliği ve testler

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

#### Çatlak başlangıcı

Çatlağın, modeldeki en büyük plastik gerinim kritik bir ε<sub>f</sub> değerine ulaştığında başladığı varsayılır. ε<sub>f</sub>,
r = 3,18 mm testlerinden bulundu (0,337) ve ardından diğer iki çentiği **öngörmek** için kullanıldı:

| Çentik yarıçapı | Öngörülen çatlama uzaması | Testler | Test ortalamasından fark |
|---|---|---|---|
| 1,52 mm | 0,645 mm | 0,572–0,610 mm | +%9,3 |
| 6,35 mm | 1,177 mm | 1,27 mm (ikisi de) | −%7,3 |

Bu kaba bir ölçüttür. Gerilme üç eksenliliğini hesaba katmaz ve çentiklerde öngörülen çatlak **yeri** güvenilir
değildir.

#### Diğer kontroller

| Kontrol | Sonuç |
|---|---|
| Yassı Al 6061 numunesi `T_020_A_1`, UTS'ye kadar olan eğri | Testten en büyük fark %0,14; UTS +%0,9. Malzeme aynı testten geldiği için bu, malzemeyi değil modeli sınar |
| Elastik kuvvet ve F = E·A·ΔL/L₀ (yuvarlak ve yassı) | %0,3 |
| Ağ: son iki ağ arasında ana çıktı | Plaka %0,1–0,5; çekme ve çentikli %0,1'in altında |
| Yanıtı bilinen simüle "testler" üzerinde ters çözümle kalibrasyon | Bilinen iki eğri de geri bulundu; boyun verme sonrası ortalama gerilme farkı %0,1'in altında |
| Kendi parçanız: delikli plaka, delik kenarındaki gerilme ve 2B plaka şablonu | %0,5 |
| Kendi parçanız: altı türden, rastgele yüklü 36 rastgele parça; her biri çok daha ince bir ağla yeniden çözüldü | En yüksek gerilme: ortanca fark %0,5; 100 parçanın 95'inde en çok %1,4, hiçbirinde %1,8'den fazla değil; yer değiştirme %0,3 içinde |
| Kendi parçanız: yanıltmak için yapılmış 49 parça (ince saclar, çok küçük delikler, eğik ve elips delikler, neredeyse aynı gerilmeli iki yer); her biri daha ince bir ağla yeniden çözüldü | En yüksek gerilme: ortanca fark %0,5; 100 parçanın 95'inde en çok %1,4, hiçbirinde %2'den fazla değil; yer değiştirme %0,6 içinde |
| Yanıltmak için yapılmış montajlar: iki metalden, yapışık ya da ayrılabilir 22 montaj; her biri daha ince bir ağla yeniden çözüldü | En yüksek gerilme: ortanca fark %0,1; hiçbirinde %1,1'den fazla değil; yer değiştirme %0,9 içinde |
| Kendi parçanız: çekilen sekiz mil ve iç basınç altında sekiz kap; ANSYS'in düzlem, eksenel simetrik elemanlarıyla | En yüksek gerilme %0,4 ile %2,4 arasında fazla; yer değiştirme %0,7 içinde |
| Kendi parçanız: ölçüleri SimLink'te değiştirilen 16 parça ve baştan o ölçülerle çizilmiş aynı parçalar | Hacim ve alan aynı; en yüksek gerilme %2,1, yer değiştirme %0,1 içinde |
| Kendi parçanız: burulan çubuk, basınç altında disk, eğri kiriş, küre biçimli boşluk ve başkaları; kesin çözümlerle | %2 içinde; yalnız boşlukta %3,9 fazla |
| Kendi parçanız: ankastre kiriş ve kiriş teorisi | Eğilme gerilmesi %0,1, uç sehimi %0,5 |
| Kendi parçanız: iç basınç altındaki boru ve Lamé formülü | Çevresel gerilme içte %0,6, dışta %1,05 |
| Kendi parçanız: aynı kiriş, kendi ağırlığı altında | Eğilme gerilmesi %0,3, uç sehimi %0,6; yer değiştirmeler ANSYS'in kendi yerçekimi yüküyle aynı |
| Kendi parçanız, *Canlı dene*: eğik yüklenen braket ve aynı yükün ANSYS'te doğrudan çözümü | Gerilme ve yer değiştirme aynı (fark %0,01'in altında); üç parçada 120 başka yönde en çok %0,4 |
| *Canlı dene*: altı parçada 240 rastgele yön, her biri başka bir ağla yeniden çözüldü | En yüksek gerilme: ortanca fark %0,6; 100 denemenin 95'inde en çok %3,4 |
| *Canlı dene*: yanıltmak için yapılmış 15 parçada 90 rastgele yön, her yön uygulamada ayrıca çözüldü | En yüksek gerilme: ortanca fark %0,8; hiçbirinde %3,7'den fazla değil |
| Kendi parçanız, *Parça doktoru*: ankastre kirişin eninde ve yüksekliğinde altı değişiklik ve kiriş teorisi | Gerilmedeki değişim %1'den az farklı |
| *Parça doktoru*: üç parçada 34 değişiklik, her biri başka bir ağla yeniden çözüldü | Gerilmedeki değişim: 100 denemenin 95'inde en çok %2 farklı; iyi ya da kötü dediği hep doğru |
| *1000 parça*: bütün ölçüleri değiştirilmiş 90 rastgele parça, her biri ayrı çözüldü | En yüksek gerilme: ortanca fark %0,4; 100 parçanın 95'inde en çok %1,4 |
| *Kırık dedektifi*: 240 gizli rastgele yük, yalnızca en çok çekilen yer verildi | İlk cevap 100 denemenin 68'inde, en çok üç cevaptan biri 100 denemenin 96'sında 45° içinde (şansla yaklaşık 15 ve 40) |
| Kendi parçanız, deliğe kuvvet: deliğe değen çelik bir pimle karşılaştırma, boşluksuz beş durum | En yüksek gerilme %−7 ile %+14 arasında; deliğin çevresine eşit yayılsaydı %15–54 düşük çıkardı |
| Kendi parçanız, pimi boşluklu deliğe kuvvet: 24 rastgele yassı kulak, deliğe değen çelik bir pimle karşılaştırma | En yüksek gerilme %−4 ile %+13 arasında, 24'ün 22'si %10 içinde; boşluksuz sayılsaydı %81'e kadar düşük çıkardı |
| Aynısı uygulamada: pimi boşluklu 12 rastgele braket ve kulak; her biri çok daha ince bir ağla yeniden çözüldü | En yüksek gerilme: ortanca fark %0,4; hiçbirinde %2,6'dan fazla değil |
| Kendi parçanız, aynı anda üç yüzeye basınç ve kendi ağırlığı; altı türün her birinden bir parça | Yer değiştirmeler ANSYS'in kendi basınç ve yerçekimi yüküyle aynı |
| Kendi parçanız, akmadan sonrası: akmaya başladığı yükün iki katıyla yüklenen altı rastgele parça, her biri daha ince bir ağla yeniden çözüldü | Yük altındaki yer değiştirme en çok %0,6, parçanın hâlâ taşıdığı yük en çok %1,8 farklı; kalan eğilme, SimLink'in ağı yeterli bulduğu parçalarda en çok %1,6, sayılara yaklaşık dediği ince bir plakada %3,7 farklı |
| Montaj, yapışık: üst üste iki farklı metalden çubuklar (dört rastgele çift), eğme | Uçta %0,8, iki metaldeki gerilmede %0,3 |
| Kendi parçanız, burkulma: tek ve iki parçalı kolon, yassı çubuk ve yana dönen dar kiriş; kesin formüllerle | Kolonlar %0,2, yassı çubuk %0,8, dar kiriş %1,7 |
| Kendi parçanız, akmadan sonrası: bütün kesiti akana kadar çekilen çubuk | Taşıma payı 1,25; teoride 1,25 |
| Kendi parçanız, akmadan sonrası: ilk akma yükünün 1,4 katıyla yüklenen ankastre kiriş | Uç sehimi %1,4, kalan eğilme 0,18 mm (teoride 0,22 mm); ilk akma yükünün 1,56 katında çöker (teoride, tutulan yüzeyin desteğine göre 1,5 ile 1,73 arası) |
| Montaj, yapışık: aynı kirişin iki parçalı hâli ve kiriş teorisi | Eğilme gerilmesi %0,1'den az, uç sehimi %0,5 |
| Montaj, yapışık: boyuna çekilen çelik ve alüminyum çubuk | Uzama %0,2 |
| Montaj, ayrılabilir: birbirinden çekilen, sonra birbirine bastırılan iki yarım | Çekilince bağlantıdan gerilme geçmez. Bastırılınca gerilme farkı %1,8 |
| Kendi parçanız: aynı köşenin yuvarlatılmış ve keskin hâli | Yuvarlatılmış: gerilme oturur. Keskin: artmaya devam eder ve uygulama buna gerçek değer demez |

![Uygulamada yassı Al 6061 numunesi: von Mises gerilmesi, ANSYS eğrisi ve ölçülen test](docs/img/flat-mesh-contour.tr.png)

*Uygulamada yassı Al 6061 numunesi `T_020_A_1`: numunenin üzerinde von Mises gerilmesi, ANSYS eğrisi (kalın) ile ölçülen
test (kesikli) ve sonucun oturduğu ağ. Test eğrisinden fark UTS'ye kadar hesaplanır; UTS'den sonra iki eğri birbirinden
ayrılır.*

Plaka analizini Workbench'te elle tekrarlamak için [adım adım rehbere](docs/elle-analiz-rehberi.md) bakın (Türkçe).

## Kurulum

### Gereksinimler

| | |
|---|---|
| İşletim sistemi | Windows 10/11 (yalnızca Windows'ta geliştirildi ve test edildi) |
| Python | 3.14 (geliştirmede kullanılan sürüm; daha eski sürümler denenmedi) |
| ANSYS | Yalnızca Simülasyon adımında çözmek için: Mechanical APDL içeren yerel bir kurulum ve **size ait geçerli bir lisans**. Yalnızca 2026 R1 ile test edildi |
| Tarayıcı | Uygulama penceresi ve PDF raporları için Microsoft Edge; Edge yoksa uygulama varsayılan tarayıcıda açılır |
| Python paketleri | ansys-mapdl-core 0.74, numpy, scipy, pandas, openpyxl, matplotlib, pyvista, python-docx, FastAPI, uvicorn, python-multipart, psutil, gmsh 5 (STEP dosyasını açar ve ağını örer; kendi lisansı AGPL'dir) ([requirements.txt](requirements.txt)) |
| Gerekmeyenler | Node.js (derlenmiş arayüz depoda hazır) |

### ANSYS olmadan neler çalışır

Uygulama, ANSYS'i ya da lisansı olmayan bir bilgisayara da kurulur ve açılır. Malzeme adımının tamamı orada çalışır;
Workbench CSV dosyası, APDL komutları ve Excel özeti de buna dahildir. Simülasyon adımında analizi hazırlayabilir, STEP dosyası
açabilir, önceki çalışmaları açabilir ve raporlarını kaydedebilirsiniz. *Çöz*, ağı sıklaştırma ve ters çözümle kalibrasyon ANSYS
gerektirir. Yardımcı soruları ANSYS olmadan da yanıtlar.

### ANSYS lisansı

SimLink hiçbir lisans, lisans sunucusu adresi ya da ANSYS dosyası içermez. Bilgisayarınızdaki ANSYS'i başlatır; ANSYS de
lisansını orada zaten nasıl ayarlandıysa öyle alır: makinedeki bir lisanstan, şirketin lisans sunucusundan ya da
üniversitenin lisans sunucusundan. **Mechanical APDL bilgisayarınızda açılıyorsa SimLink de onu başlatabilmelidir.**

- Lisans sunucunuza yalnızca VPN üzerinden erişiliyorsa çözmeden önce VPN'e bağlanın.
- Uygulama İstanbul Teknik Üniversitesi (İTÜ) lisansıyla geliştirildi; bu yüzden arayüzdeki bazı iletilerde "İTÜ VPN"
  yazar. Başka bir lisans kullanıyorsanız bunu "lisans sunucunuza bağlantı" olarak okuyun. Programdaki hiçbir şey
  İTÜ'ye bağlı değildir.
- ANSYS Student sürümü denenmedi.
- ANSYS'i lisans koşullarınıza uygun kullanmak sizin sorumluluğunuzdadır.

### Kurulum adımları

PowerShell'de:

```powershell
git clone https://github.com/burakkenn/simlink.git
cd simlink
py -3.14 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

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
Alternatif olarak `.\SimLink.bat` uygulamayı konsolla başlatır ve tarayıcıda http://127.0.0.1:8502 adresini açar. Günlük
(log) dosyaları `%LOCALAPPDATA%\SimLink\` klasöründedir.

### Simülasyon adımını ANSYS olmadan denemek

Bir test modu, ANSYS'in yerine bir taklidini koyar. **Simülasyon sonuçları o zaman uydurmadır** ve yalnızca uygulamanın
nasıl çalıştığını görmeye yarar; Malzeme adımı her zamanki gibi hesap yapar. Çalışmalar yine çalışma klasörüne yazıldığı
için burada ayrı bir klasör belirtilir:

```powershell
$env:SIMLINK_FAKE_MAPDL = "1"
$env:SIMLINK_OUT_ROOT = "$env:TEMP\simlink-demo"
.venv\Scripts\python -m uvicorn webapi.main:app --port 8651
```

Ardından http://127.0.0.1:8651 adresini açın.

## Kullanım

Uygulama Türkçe açılır; İngilizce için sağ üstteki **EN** düğmesine tıklayın. İki adım sol üsttedir: *Malzeme* ve
*Simülasyon*. *Geçmiş* ile açık ya da koyu tema seçimi sağ üsttedir. Kendi veriniz olmadan denemek için Malzeme adımında
*Örnek veriyle dene* düğmesine tıklayın (yapay bir çelik eğrisi).

İki adımda da sağdaki panel ana değerleri gösterir. Altındaki satırlar ayrıntıları açar; her satırda o anki durum yazar,
örneğin *Ağ: 2. adımda oturdu*.

### Malzeme adımını kullanmak

1. **Veriyi yükleyin.** Tek bir dosya ya da birkaç tekrar testini birlikte bırakın.
   - Sütunlar, birimler ve numune *Dosya ve numune bilgisi* satırındadır.
   - *Kuvvet–Uzama:* sütunları seçin, kesit alanı A₀ (mm²) ve ölçü boyu L₀ (mm) değerlerini girin. A₀, çaptan ya da
     genişlik ve kalınlıktan da hesaplanır. Dosyada A₀ ve L₀ varsa kendiliğinden dolar.
   - *Gerilme–Gerinim:* gerilme MPa cinsinden; yüzde olarak verilmiş gerinim algılanır ve dönüştürülür. Numune bilgisi
     burada isteğe bağlıdır; simülasyon bunu model için kullanır.
   - Test sırasında ekstensometre çıkarıldıysa *Devam sütunu* altında travers yer değiştirmesini seçin.
   - Kopma sonrası veri otomatik kesilir.
   - Test yok, elinizde yalnızca hazır bir pekleşme tablosu mu var? *Workbench tablosu yükle* düğmesine tıklayın, E ve
     ν'yü girin.
2. **Elastik bölgeyi kontrol edin.** E doğrusu eğrinin doğrusal kısmını izlemiyorsa eğrinin üzerindeki iki turuncu tutamağı
   sürükleyin. Aynı aralık *E hesap aralığı* satırında yazılarak da girilir; bilinen bir E de orada girilir.
3. **Sonuçları inceleyin.** Grafiğin altındaki *Test eğrisi*, *Gerçek eğri* ve *Boyun sonrası (tahmin)* görünümü değiştirir.
   *Bütün sonuçlar* bütün değerleri, *Numuneler* tekrar testlerini listeler. Ölçüldüyse Z'yi *Dosya ve numune bilgisi*
   altında girin.
4. **Malzemeyi kullanın.** *Bu malzemeyle simülasyona geç* Simülasyon adımında *Kendi parçan* ekranını açar;
   parçanız da hazır numuneler de bu malzemeyi alır. Malzemeyi kendi ANSYS modelinizde
   kullanacaksanız *Workbench tablosu* satırını açıp CSV dosyasını indirin ve *Engineering Data → Plasticity → Multilinear
   Isotropic Hardening* içine yapıştırın ya da APDL komutlarını kopyalayın. Engineering Data'daki gerilme birimi **MPa**
   olmalıdır. Tablo 1,0 plastik gerinime kadar gider; UTS sonrasındaki satırlar tahmin olarak işaretlenir.

### Simülasyon adımını kullanmak

Neyin çözüleceğini sol üstteki *Kendi parçan* ve *Hazır numuneler* seçer. Aşağıdaki adımlar hazır numuneler içindir.

1. **Numuneyi seçin:** *Delikli plaka*, *Çekme numunesi* (yuvarlak ya da yassı) veya *Çentikli çekme* numunesine, ardından
   *Bunu incele* düğmesine tıklayın. Çekme ve çentikli çekmede panelde malzemenin adı yazar; *değiştir* sizi Malzeme
   adımına geri götürür.
2. **Ölçüleri** kaydırıcılarla ya da yazarak **girin**; ekrandaki numune buna göre değişir. Malzeme adımında girilen ölçüler
   hazır gelir; testte olmayan değerler işaretlenir. Kalan ölçüler *Diğer ölçüler* altındadır. Çentikli numunenin
   kuvvet–uzama testlerini *Test karşılaştırması* altında yükleyin. Parametre çalışması yapmak için *Birden çok ölçü dene*
   altında en fazla iki parametre seçin.
3. ***Çöz* düğmesine basın.** Çözüm arka planda çalışır; biten durumlar hemen görünür. *Durdur*, çözülmekte olan durum
   bitince çalışmayı durdurur. Bir plaka durumu saniyeler, yuvarlak numune yaklaşık bir dakika, 3B yassı numune 10–20
   dakika sürer.
4. **Sonucu numunenin üzerinde okuyun.** Renkler gerilmeyi, plastik gerinimi ya da yer değiştirmeyi gösterir. Numuneyi
   çevirmek için sürükleyin. Çekme ve çentikli çekmede eğrinin altındaki kaydırıcı çözüm boyunca ilerler: numune,
   işaretli nokta ve iki değer onu izler. Plakada kaydırıcı %0 ile %100 arasındaki yüktür: plaka onu izler, Heywood
   eğrisindeki nokta yerinde kalır. *İçini göster* yuvarlak numunenin dörtte birini çıkarır, *Grafiği büyüt* tam grafiği açar.
5. *Ağ* ve *Sonuç tablosu* satırlarını **kontrol edin**. *Klasörü aç*, çalışmanın dosyalarını gösterir.
6. **İsteğe bağlı:** ağı bir adım daha sıklaştırın (*Ağ*), boyun verme sonrası pekleşme eğrisini kalibre edin (*Ters
   çözüm*), *Çatlak başlangıcı* değerini bulun ya da PDF/Word raporu kaydedin (*Raporu kaydet*). *Geçmiş*, önceki
   çalışmaları yeniden açar ve önceki bir çalışmanın eğrisini şimdikinin üzerine çizer.

Yassı/yuvarlak seçimi için: Malzeme adımındaki ayar **test** numunesinin, Simülasyon adımındaki ayar **modelin** şeklidir.
Test değişince model onu izler; tersi geçerli değildir.

Malzeme adımında birkaç testin ortalaması açıksa model bu testlerin ortalama ölçülerini alır, grafikte de her testin
eğrisi çizilir.

### Kendi parçanızı kullanmak

1. **Dosyayı açın:** *STEP dosyası seç* düğmesine tıklayın ya da dosyayı pencereye bırakın. Dosyada tek bir parça ya da
   en fazla 30 parçalı bir montaj olabilir. Ölçüler mm olarak yazar, böylece yanlış birim göze çarpar.
2. **Malzemeyi seçin:** *Malzeme* altında E ve ν şarttır. Akma gerilmesi yoksa uygulama parçanın dayanıp dayanmadığını
   söyleyemez; yoğunluk yoksa kütle göstermez. Montajda bu satırın adı *Parçalar ve bağlantılar* olur: her parçaya malzeme,
   her bağlantıya *Yapışık* (kaynak, yapıştırma) ya da *Ayrılabilir* (cıvatayla tutulan, birbirine yalnız yaslanan
   yüzeyler) seçin. Ayrılabilir bağlantıların hesabı daha uzun sürer.
3. **İsterseniz ölçüleri değiştirin:** *Ölçüler* altında bir deliğe, mile, yuvarlatmaya ya da düz yüzeye dokunun; kaydırıcıyı
   kullanın ya da sayıyı yazın. Turuncu bir kenara dokunursanız o kenar yuvarlatılır. Aynı ölçüdeki delikler ve
   yuvarlatmalar birlikte değişir; istemezseniz *Yalnız bu* seçeneğini kullanın. Silik görünen şekil parçanın dosyadaki
   hâlidir; dosyanın kendisi hiç değişmez. *STEP olarak kaydet* yeni hâli ayrı bir dosyaya yazar. Bu özellik tek parçalı
   dosyalar içindir.
   *Aralıkta çöz* seçili ölçüyü birkaç değerde çözer: başlangıcı, bitişi ve kaç ölçü istediğinizi yazın. Sonuçta bir satıra ya
   da noktaya dokununca parça o ölçüye geçer; renkli sonucunu açabilir ya da *Bu ölçüyü kullan* ile o ölçüde kalabilirsiniz.
4. **Nereden tutulduğunu ve yüklendiğini gösterin:** *Sabitle* ile yerinden oynamayan yüzeylere, *Yük uygula* ile kuvvet
   (N) ya da basınç (MPa) taşıyan yüzeylere dokunun. Parçayı çevirmek için sürükleyin. Oklar her yükün yönünü gösterir.
5. ***Çöz* düğmesine basın** ve karar cümlesini okuyun. Paneldeki sayı, sabit yüzeylerden uzaktaki en büyük gerilmedir:
   onlara parça köşegeninin %4'ünden yakın yerler sayılmaz. Renkler parçanın tamamını gösterir. *Yükü uygula* yükü %0'dan %100'e kadar bindirir. Montajda bütün
   parçalar bir tabloda listelenir; satıra basınca yalnız o parça görünür.
6. *Ağ* satırını **kontrol edin**; çözülen bütün ağlar orada listelenir.
7. **Akma aşıldıysa** *Akmadan sonrasını hesapla* düğmesine basın (birkaç dakika, ayrıntılı bir parçada yarım saate kadar). Kaydırıcı artık parçayı yükler ve
   sonra bırakır. Parça, çözüm sırasında Malzeme adımında yüklü olan çekme testinin malzemesindense o testin pekleşme
   eğrisi kullanılır; değilse malzemenin hiç pekleşmediği kabul edilir, bu da güvenli taraftadır. Bu hesap tek parçalı
   dosyalar içindir.

Aşağıdaki dört araç, çözülen parçanın üstünde durur. Bu parçada kullanılamayan araç soluk görünür ve nedenini yazar;
ayrıntısı için üstüne basın.

8. **Başka yönleri görmek için** *Canlı dene* düğmesine, sonra *Başlat*'a basın. ANSYS parçayı bir kez birkaç yönde çözer (bir iki dakika); sonrası
   anında olur. Turuncu topu sürükleyin ya da bir yöne basın, yükü ve malzemeyi değiştirin. Bu hızlı hesap ilk yük için
   sıklaştırılmış ağı kullanır, bu yüzden başka bir yönde ya da malzemede gerilme biraz oynayabilir; kesin karar için
   *Bu hâliyle ANSYS'te çöz* düğmesine basın. Tek parçalı dosyada, tek kuvvetle ve kendi ağırlığı kapalıyken çalışır.
9. **Kırılmış bir parçada yükün hangi yönden gelmiş olabileceğini bulmak için** *Kırık dedektifi* düğmesine basın ve parçanın kırıldığı yere dokunun.
   *Canlı dene* ile aynı yönleri kullanır; daha önce çözülmediyse ANSYS bir kez çözer. *Kırığa uyum*, o yöndeki yükte kırılan
   yerdeki çekmenin parçadaki en büyük çekmeye oranıdır: %100 ise parça en çok orada çekilir. Yalnızca çekme sayılır,
   çünkü malzemenin bastırıldığı yerde çatlak açılmaz. En çok üç şüpheli yön
   listelenir; turuncu topu sürükleyerek kendiniz de arayabilirsiniz. Beyaz kenarlı siyah çizgi, çatlağın en büyük çekmeye dik
   açılacağı varsayımıyla çizilir. Yükün seçtiğiniz yüzeyden bindiğini varsayar ve doğrusal hesap kullanır: çizik, kaynak
   hatası ya da başka yüzeye gelen darbe hesaba girmez. Sabitlenen yüzeyin kenarındaki kırıkta yön kesin çıkmaz. Tek
   parçalı dosyada, tek kuvvetle, kendi ağırlığı kapalıyken ve akma gerilmesi belliyken çalışır.
10. **Parçayı iyileştirmek için** *Parça doktoru* düğmesine, sonra *Başlat*'a basın. SimLink, sabit ya da yüklü olmayan yüzeylerde en çok on
   bir küçük değişiklik bulur, her birini çözer, sonra en iyilerini birlikte dener (basit bir parçada yaklaşık 10 dakika;
   durdurursanız o ana kadar çözülenler kalır). *Güçlendir* gerilmeyi düşürenleri, *Hafiflet* güvenlik katsayısı seçtiğiniz
   sınırın üstünde kalırken malzeme kazandıranları sıralar. Bir satırı açınca şeklin eski ve yeni hâli görünür; *Bu
   değişikliği uygula* onu parçaya geçirir, dosyanız değişmez. Tek parçalı dosyada ve akma gerilmesi belliyken çalışır.
   Yalnız bu yüke göre karar verir; değişen parçanın yerine sığıp sığmadığına siz bakın.
11. **1000 parçadan kaçının dayanmayacağını görmek için** *1000 parça* düğmesine basın. Her parçaya rastgele bir dayanım ve yük verilir;
   ±, 100 parçadan 95'inin kaldığı aralıktır (normal dağılım, farklar birbirinden bağımsız). Parça, birkaç numuneyle test
   edilmiş malzemedense dayanım farkı o testlerden hesaplanır; ötekiler sizin tahmininizdir. *Ölçü farkını da kat*, en yüksek
   gerilmeye yakın en çok dört ölçüyü ANSYS'te beşte bir küçük ve beşte bir büyük çözer (yaklaşık 5 dakika) ve etkilerini oradan
   alır; o ana kadar ölçü farkı sayılmaz. *Dayanmaz*, sabit yüzeylerden uzaktaki en yüksek gerilmenin akmayı aşmasıdır,
   kırılma değildir. Tek parçalı dosyada, kendi ağırlığı kapalıyken ve akma gerilmesi belliyken çalışır.

### Yardımcı'yı kullanmak

1. Sağ alttaki *Yardımcı* düğmesine basın. Menünün altında açılır; ikisini birlikte kullanabilirsiniz.
2. *ChatGPT ile giriş yap* düğmesine basın ve tarayıcınızda açılan sayfada izin verin. Bu bir kez yapılır. Claude ile
   kullanmak için bilgisayarınızda Claude Code kurulu ve girişi yapılmış olmalıdır; Yardımcı'nın *Ayarlar*ından seçilir.
3. Sorunuzu ya da isteğinizi yazın. Yeşil sayılar ANSYS sonuçlarıdır: yapay zekâ yalnızca hangi sayının nereye geleceğini
   söyler, sayıyı SimLink yazar. Yazının geri kalanında yanılabilir.
4. Bir öneri kartı gelirse kontrol edip düğmesine basın. Hafifletme ve güçlendirme planında değişmeyecek ölçüleri (delikler,
   duvarlar, dış ölçüler…) ve en düşük güvenlik katsayısını seçersiniz; değişiklikleri *Parça doktoru* ANSYS'te dener.

| Yapay zekâya gider | Gitmez |
|---|---|
| Sorunuz ve sohbet; açık ekrandaki ölçüler, yüzeyler, malzeme, yük ve sonuç sayıları | STEP ve test dosyaları, dosya adları, klasörler |

*Ayarlar*dan kapattığınızda hiçbir yere bir şey gönderilmez. ChatGPT girişi, Windows'un hesabınıza bağlı şifrelemesiyle
`%LOCALAPPDATA%\SimLink\yardimci.bin` dosyasında saklanır ve *Çıkış yap* ile silinir.

### Simülasyon sonuçlarını okumak

| Durum | Anlamı |
|---|---|
| tamam | Çözüldü |
| geçersiz | Geçersiz girdi (örneğin plakadan geniş delik); ANSYS'e gönderilmedi |
| hata | Bu durum çözülemedi; diğer durumlar etkilenmez. ANSYS'in kendisi kapandıysa kalan durumlar da çözülemez |
| yakınsamadı | Çözücü sona ulaşamadı; eğrinin çözülen kısmı saklanır |

| Uyarı | Anlamı | Ne yapmalı |
|---|---|---|
| ağ yetersiz | Ana çıktı son sıklaştırmada hâlâ %2'den fazla değişti | Bu sonuca güvenmeyin |
| yerel değerler oturmadı | Kuvvet oturdu, ama en büyük gerilme ya da plastik gerinim hâlâ %2'den fazla değişiyor | Yerel değerleri kullanmadan önce ağı bir kez daha sıklaştırın |
| referanstan sapma | Sonuç referanstan toleransın izin verdiğinden fazla farklı | Önce formülün orada geçerli olup olmadığını, sonra modeli kontrol edin |

Her çalışma `Documents\SimLink\runs\<date-time>_<template>` klasörüne kaydedilir:

| Dosya | İçerik |
|---|---|
| `inputs.json`, `results.csv` | Girdiler; her durum için bir satır |
| `case_XXX_curve.csv`, `case_XXX_<type>.png` | Eğriler; von Mises, plastik gerinim ve yer değiştirme görüntüleri (`…_en.png`: İngilizce etiketli) |
| `case_XXX_scene.json` | Numunenin üzerinde gösterilen 3B sonuç |
| `parca.step`, `parca.json` | Kendi parçanız: dosyanın kopyası ve yüzeyleri |
| `parca_dosya.step`, `parca_dosya.json` | Başka ölçülerle çözülen kendi parçanız: dosyadaki hâli (`parca.step` bu durumda değişen parçadır) |
| `olcu_001.step`, `olcu_001.json`, … | Bir aralıkta çözülen kendi parçanız: her ölçüdeki hâli |
| `parcalar.json` | Montaj: her parçanın her ağdaki sonuçları |
| `akma_sonrasi.json`, `akma_sonrasi_scene.json` | Kendi parçanız, akmadan sonrası: sayılar ve 3B sonuç |
| `ag_001.json`, `canli.json` | Kendi parçanız: ağın ayarı ve *Canlı dene* ile *Kırık dedektifi* için bu yönlerin sonuçları |
| `doktor.json`, `doktor_NNN*.json` | Kendi parçanız: *Parça doktoru*nun denediği değişiklikler; her birinin şekli, çizimi ve renkleri |
| `bin_parca.json` | Kendi parçanız: *1000 parça* için biraz küçük ve biraz büyük çözülen ölçüler |
| `ag_gecmisi.csv` | Ağ geçmişi: her ağın eleman sayısı, ana değeri ve yerel değerleri |
| `ters_cozum/` | Ters çözümle kalibrasyon: bütün denemeler (`denemeler.csv`) ve bulunan eğri (`egri.csv`) |

## Yöntemler

**Elastisite modülü ve akma.** E'nin hesap aralığı, tahmin edilen akma dayanımına göre yerleştirilir (ISO 6892-1 Ek G
esas alınır). Belirgin akma gösteren çeliklerde ANSYS tablosu alt akma gerilmesinden başlar ve Lüders platosu yatay
tutulur. E elle girilmişse ve ölçülen E bunun yarısından azsa (yalnızca travers verisi), makinenin elastik esnemesi
uzamadan çıkarılır (makine esnekliği düzeltmesi).

**Boyun verme sonrasına uzatma.** UTS'den sonra eğri, Swift–Voce karışımıyla uzatılır: α·Swift + (1−α)·Voce. Kesit
daralması **Z** biliniyorsa α, Bridgman düzeltmeli kopma noktasından belirlenir (boyun şekli Le Roy'dan); bilinmiyorsa
α = 0,5 alınır ve kaydırıcıyla değiştirilebilir.

**Ağ yakınsaması.** Her durum önce kaba bir ağda çözülür, ardından ana çıktı (K<sub>t</sub>, F<sub>max</sub> ya da tepe kuvveti) %2'den az
değişene kadar ağ sıklaştırılır; en fazla dört ağ denenir. Çekme şablonları, tepe kuvvetindeki en büyük von Mises
gerilmesini ve plastik gerinimi de izler; bunlar kuvvetten daha geç oturur. Biri hâlâ %2'den fazla değişiyorsa uygulama
bunu belirtir ve süre tahminiyle birlikte, altıncı ağa kadar ek sıklaştırma önerir. Önceki sonuçlar saklanır. Üç veya
daha fazla ağ varsa sonsuz ince ağdaki değer Richardson ekstrapolasyonuyla tahmin edilir.

**Ters çözümle kalibrasyon.** Boyun vermeye kadar olan eğri testten gelir ve değiştirilmez. Tek bir parametre, Malzeme
adımının boyun verme sonrası uzatmasını yukarı ya da aşağı eğer; sınırlı aralıkta yapılan bir arama, parametre bulunana
kadar her denemede (en fazla 40) numuneyi çözer. Ortalama fark %2'nin altındaysa uyum kabul edilir. Önce ilk uzatma
çözülür ve ondan daha kötü bir eğri hiçbir zaman önerilmez. Tepe kuvvetinden sonra da veri içeren bir test gerektirir;
yuvarlak numunelerde yaklaşık 10–20 dakika, yassı numunelerde 1–2 saat sürer.

**Çatlak başlangıcı.** ε<sub>f</sub>, ya testin kopma uzamasına kadar çekilen bir çözümden okunur ya da elle girilir.

## Sınırlamalar

SimLink yalnızca Windows'ta çalışır.

### Malzeme adımının sınırları

- Ölçülen gerçek gerilme–gerinim eğrisi boyun vermeye (UTS) kadar geçerlidir. Sonrası tümüyle Swift–Voce tahminidir;
  Simülasyon adımındaki ters çözümle kalibrasyon bu tahmini belirli bir test için düzeltebilir.
- Bridgman düzeltmesi yuvarlak çubuklar için geliştirilmiştir; yassı numunelerde yaklaşıktır.
- Travers verisinden bulunan E çoğunlukla fazla düşüktür. E 40–450 GPa dışındaysa uygulama uyarır.
- Poisson oranı bu verilerden bulunamaz; elle girilir (varsayılan 0,30, 0,5'ten küçük olmalı).
- %0,2 plastik gerinimden önce kopan gevrek malzemelerde yalnızca E, UTS ve uzama verilir, plastisite tablosu verilmez.
  Çekme ve çentikli çekme simülasyonları bu tabloyu gerektirir.
- En az 20 veri noktası gerekir.
- Johnson–Cook gibi gerinim hızına veya sıcaklığa bağlı bir model yoktur; bunun için başka testler gerekir.

### Simülasyon adımının sınırları

- STEP parçasında yuvarlak deliklerin ve millerin çapı, iki düz yüzey arasındaki yuvarlatmaların yarıçapı, komşuları
  kendisine dik olan düz yüzeylerin yeri ve düz keskin kenarlar değiştirilebilir. Serbest biçimli yüzeyler, konik
  delikler, pahlar ve montajlar değiştirilemez; böyle bir yüzeye dokununca uygulama bunu söyler.
- Kendi parçanız küçük yer değiştirme kabulüyle çözülür: moment ve titreşim yoktur. Burkulma (ince parçanın yana kaçıp çökmesi), kusursuz bir parça
  için doğrusal bir tahmindir; gerçek parça biraz daha erken burkulur. Ayrılabilir bağlantılı montajlarda, akmadan
  sonrasında, *Canlı dene*de ve *1000 parça*da burkulmaya bakılmaz.
- Montajda parçalar yalnız yüzeyleri birbirine tam değiyorsa bağlanır; CAD dosyasındaki boşluk onları ayrı bırakır.
  Cıvataların sıkma kuvveti hesaba katılmaz. Yapışık bağlantıda gerçek bir montajın cıvataları burada görünenden çok
  daha fazla zorlanır. Ayrılabilir bağlantılar boşluksuz başlar ve sürtünme katsayısı 0,15'tir.
- Yuvarlak bir deliğe yana doğru verilen kuvvet, delikte boşluğu olmayan bir pim gibi etki eder: pimin yaslandığı yarıya biner.
  Pim delikten inceyse aradaki farkı *Pim boşluğu* olarak girin (deliğin en çok %15'i): pim o zaman dar bir şeride yaslanır,
  oradaki gerilme birkaç kat yüksek olabilir. *Canlı dene*, *Kırık dedektifi* ve *1000 parça* pim boşluğuyla çalışmaz. Pim yükü
  eklenmeden önce kaydedilmiş çalışmalar çözüldükleri yükle kalır; orada kuvvet deliğin çevresine eşit yayılmıştır.
- Kendi parçanızın sabit yüzeyleri hiç kımıldamaz; bu yüzden kenarlarındaki gerilme çoğunlukla gerçekte olandan yüksektir.
- Akmadan sonrasında kendi parçanızın taşıma payı, parçanın çöktüğü ya da sabit yüzeylerden uzakta plastik gerinimin
  %5'i geçtiği yerde biter. Arama yükün 4 katında durur; ötesi için yalnızca "4 kattan fazla" yazar. Aralıkta hesaplanmaz; istediğiniz ölçüyü tek başına çözün. Tekrarlı yük ve yırtılma hesaplanmaz.
- Yalnızca çatlak başlangıcı tahmin edilir. Çatlak ilerlemesi ve kopmadaki kuvvet düşüşü modellenmez.
- Aynı anda tek çözüm çalışır.
- Yardımcı internet ve bir ChatGPT ya da Claude hesabı ister; açıklamaları yanlış olabilir. Parçanın yeni bir şeklini
  çizemez, yalnızca *Parça doktoru*nun yapabildiği değişiklikleri önerir.
- Ağ yalnızca ana çıktı için otomatik sıklaştırılır; yerel değerler elle ek sıklaştırma gerektirebilir.
- Ters çözümle kalibrasyon, tek bir alaşımın iki gerçek yassı numunesinde denendi ve bunlardan biri kabul sınırına
  ulaşamadı.

## Geliştirme

Malzeme adımının hesapları (kendi Python paketinde):

```
pipeline.py     giriş noktası: analyze() bütün analizi çalıştırır
io.py           test dosyalarını okur; units.py, meta.py, loops.py ve dropout.py makine çıktılarını ele alır
elastic.py      E, %0,2 ofset akma, üst ve alt akma
tensile.py      UTS, uzamalar, gerçek gerilme–gerinim
hardening.py    Hollomon, Ludwik, Swift ve Voce uyarlamaları
extrapolate.py  boyun verme sonrasına uzatma
average.py      tekrar testlerinin ortalaması
ansys_export.py Workbench tablosu ve APDL komutları
```

Projenin geri kalanı:

```
simlink/          Simülasyon adımının hesapları ve ANSYS modelleri
  session.py      ANSYS'i bulur ve başlatır
  runner.py       durumları çözer, ağ yakınsaması, referans kontrolü, çalışma klasörünü yazar
  outputs.py      her sonuç sütununun anlamı ve birimi
  symbols.py      sonuç ve ölçü adlarının ekranda nasıl yazıldığı
  meshstats.py    ağlar arası değişim, Richardson ekstrapolasyonu, süre tahmini
  calibrate.py    boyun verme sonrası eğrinin ters çözümle kalibrasyonu
  fracture.py     çatlak başlangıcı
  compare.py      çentikli test eğrilerini okur
  specimen.py     model ölçülerini test numunesinden doldurur
  sweep.py        parametre ızgarası (en fazla iki parametre)
  references.py   el hesapları
  materials.py    malzemeyi Malzeme adımından alır
  history.py      önceki çalışmaları yeniden açar
  pictures.py     kontur görüntüleri (PyVista)
  scene3d.py      tarayıcı için 3B sonuç (case_XXX_scene.json)
  report.py       PDF/Word raporu
  i18n.py         i18n/en.json içindeki İngilizce metinler
  cleanup.py      geride kalan ANSYS süreçlerini kapatır
  templates/      plate.py, tensile.py, flat.py, notched.py
  part/           kendi parçanız: STEP dosyası ve ağ (Gmsh), yükler, ANSYS modeli, karar
webapi/           FastAPI sunucusu ve arka plan işleri (fake.py: testler için ANSYS taklidi)
  material/       Malzeme adımının sunucu tarafı, /api/mat altında
  helper.py       Yardımcı: soru ve yanıt (kuralları helper_rules.md; hesaplar chatgpt.py ve claude_code.py)
web/              Svelte 5 arayüzü (src/material: Malzeme adımı; src/part: kendi parçanız; src/helper: Yardımcı); dist/ derlenmiş sürümdür
i18n/en.json      uygulamadaki her Türkçe metnin İngilizcesi
samples/          "Örnek veriyle dene" düğmesinin yapay çelik eğrisi
validation/       geçerleme bölümünün dayandığı veriler ve betikler
launcher.pyw      masaüstü penceresi
```

İki adımın hesapları da arayüzden bağımsızdır.

Testler (ANSYS gerekmez; ANSYS testleri atlanır). Uçtan uca testten önce arayüzü derleyin; bu test Edge kullanır:

```powershell
.venv\Scripts\pytest -q
npm --prefix web install
npm --prefix web test
npm --prefix web run build
npm --prefix web run e2e
```

`.github/workflows/test.yml` içindeki iş akışı, bu testleri GitHub'da her push'ta çalıştırmak için
hazırlandı (3B görüntü çizen testler orada atlanır).

Gerçek ANSYS ile testler:

```powershell
$env:SIMLINK_MAPDL = "1"; .venv\Scripts\pytest -m mapdl
```

ANSYS taklidiyle geliştirme sunucusu (iki terminal):

```powershell
$env:SIMLINK_FAKE_MAPDL = "1"; .venv\Scripts\python -m uvicorn webapi.main:app --port 8651
npm --prefix web run dev
```

`web/` içinde bir değişiklikten sonra `npm --prefix web run build` çalıştırın ve kullanıcıların Node.js'e ihtiyaç duymaması
için `web/dist/` klasörünü commit'leyin. `docs/` içindeki tasarım notları Türkçedir.

### Dokümantasyon

Bu sayfanın İngilizcesi (`README.md`, varsayılan) ve Türkçesi (`README.tr.md`) vardır. İkisini aynı commit'te
değiştirin. Bölümleri, tabloları, sayıları, komutları veya görselleri artık eşleşmiyorsa ya da bir bağlantı veya görsel
eksikse `tests/test_readme.py` hata verir. Yazı içeren görseller çift olarak tutulur: `name.png` (İngilizce) ve
`name.tr.png` (Türkçe).

### Diller

Arayüzün, iletilerin, Excel özetinin, raporların ve görüntülerin bütün metinleri tek dosyadadır: `i18n/en.json`. Türkçe
metin anahtar, İngilizce metin değerdir. Yeni bir metin eklemek için metni kodda Türkçe yazın (arayüzde `t('…')`, sunucu
iletilerinde düz metin) ve İngilizce satırını bu dosyaya ekleyin. Çeviri eksikse testler hata verir ve metni belirtir.
Cümle içindeki değerler `{name}` biçiminde yazılır. Çeviri yalnızca metin gösterilirken yapılır; bu yüzden hesaplar,
birimler, çalışma dosyaları ve dosya okuma dilden etkilenmez.
