[English](README.md) | **Türkçe**

<img src="assets/icon.png" width="96" alt="MaterialFit simgesi">

# MaterialFit

**Laboratuvar test verisini, mühendislik simülasyonunda doğrudan kullanılabilecek malzeme özelliklerine dönüştüren
masaüstü tarzı bir uygulama.**

Mühendisler parçaları üretmeden önce bilgisayarda simüle eder. Simülasyonun doğru sonuç vermesi için malzemenin gerçek
davranışını bilmesi gerekir: ne kadar rijit olduğunu, ne zaman kalıcı olarak şekil değiştirmeye başladığını, ne zaman
koptuğunu. Bu bilgi *çekme testinden* gelir: bir makine metal numuneyi kopana kadar çeker ve binlerce ham sayı kaydeder.
Bu sayıları simülasyon girdisine çevirmek çoğunlukla elle yapılan bir hesap tablosu işidir ve küçük bir hata kolayca
gözden kaçar.

MaterialFit bu adımı üstlenir. Test makinesinden çıkan dosyayı bırakın, sonucu grafik üzerinde kontrol edin ve yaygın
bir simülasyon programı olan ANSYS için tabloyu dışa aktarın.

![Ölçülmüş bir alüminyum testiyle MaterialFit: gerilme–gerinim eğrisi ve hesaplanan malzeme özellikleri](docs/screenshot.tr.png)

*Gerçek bir alüminyum testi (Al 6061-T651): ölçülen eğri ve bu eğriden hesaplanan malzeme özellikleri.*

### Kısaca

- **Gerçek laboratuvar sonuçlarıyla karşılaştırıldı:** çelik ve bakır alaşımları üzerinde yayımlanmış 23 test.
  Laboratuvar değerlerinden medyan fark: rijitlikte %0,6, akma dayanımında %0,2, çekme dayanımında %0,04. İyi
  *çalışmadığı* durumlar da [ayrıca listelendi](#zayıf-kaldığı-durumlar).
- **Gerçek makine dosyalarını okur:** farklı birimler, diller ve sütun düzenleri; aynı anda en fazla 30 tekrar testi.
- **Sessizce tahmin etmek yerine uyarır:** sonucun ne kadar belirsiz olduğunu gösterir ve tahmini değerleri tahmin
  olarak işaretler.
- Her değişiklikte **300'den fazla otomatik test** çalışır.

**Mühendislik konuları:** malzeme mekaniği · çekme testi (ISO 6892-1) · plastisite ve pekleşme modelleri · sonlu
elemanlar analizi girdisi (ANSYS)

**Kullanılan teknolojiler:** Python (NumPy, SciPy, pandas, FastAPI) · Svelte / TypeScript · GitHub Actions üzerinde
otomatik testler

**Hakkında:** İstanbul Teknik Üniversitesi (İTÜ) Metalurji ve Malzeme Mühendisliği öğrencisi
[Burak Can](https://github.com/burakkenn) tarafından geliştirilen kişisel bir proje. Mühendislik gereksinimlerini ben
belirledim ve sonuçları ben kontrol ettim; kod, yapay zekâ desteğiyle (Claude) yazıldı. Kardeş proje
[SimLink](https://github.com/burakkenn/simlink/blob/master/README.tr.md), simülasyonları Python üzerinden ANSYS'te
çalıştırır.

---

*Sayfanın geri kalanı teknik dokümantasyondur.*

**İçindekiler:** [Özellikler](#özellikler) · [Geçerleme](#geçerleme-ve-doğrulama) · [Kurulum](#kurulum) ·
[Kullanım](#kullanım) · [Sınırlamalar](#sınırlamalar) · [Geliştirme](#geliştirme)

## Özellikler

| Girdi | Çıktı |
|---|---|
| Kuvvet–uzama veya gerilme–gerinim verisi içeren CSV, TXT, Excel ya da `.lis` dosyaları | E, R<sub>p0,2</sub>, üst/alt akma, UTS (çekme dayanımı), üniform uzama ve kopma uzaması |
| Tek test ya da aynı malzemenin en fazla 30 tekrar testi | Gerçek gerilme–gerinim eğrisi, R² değerleriyle Hollomon ve Ludwik uyarlamaları |
| İsteğe bağlı: bilinen E, kesit daralması Z | Çok doğrulu izotropik pekleşme tablosu (Workbench CSV ve APDL `TB,PLAS,,,,MISO`) |

- **Elastisite modülü** otomatik bulunur. Hesap aralığı, tahmin edilen akma dayanımına göre yerleştirilir (ISO 6892-1
  Ek G esas alınır) ve elle kaydırılabilir. E ve R<sub>p0,2</sub>, aralık biraz kaydırıldığında ne kadar değiştiklerini gösteren
  bir ± payıyla verilir.
- **Akma:** %0,2 ofset yöntemi; belirgin akma varsa ayrıca üst ve alt akma. Bu tür çeliklerde ANSYS tablosu alt akma
  gerilmesinden başlar ve Lüders platosu yatay tutulur.
- **Sabit E:** E biliniyorsa (el kitabı, ekstensometreli test, modal test) girilebilir; R<sub>p0,2</sub> ve ANSYS tablosu bu
  değeri kullanır. Ölçülen E, girilenin yarısından azsa (yalnızca travers verisi), makinenin elastik esnemesi uzamadan
  çıkarılır (makine esnekliği düzeltmesi).
- **Boyun verme sonrasına uzatma (tahmin):** UTS'den sonra çekme testi yerel gerilmeyi artık doğrudan vermez. Eğri,
  Swift–Voce karışımıyla uzatılır: α·Swift + (1−α)·Voce. Kesit daralması **Z** biliniyorsa α, Bridgman düzeltmeli
  kopma noktasından belirlenir (boyun şekli Le Roy'dan); bilinmiyorsa α = 0,5 alınır ve kaydırıcıyla değiştirilebilir.
- **Gerçek makine dosyaları:** kN veya N, yüzde ya da oran olarak gerinim, birim satırları, Türkçe/Almanca başlıklar ve
  ondalık virgül, tek dosyada birden fazla numune, boşaltma–yeniden yükleme döngüleri ve kopmadan önce çıkarılmış
  ekstensometre (eğri travers sütunuyla sürdürülür).
- **Tekrar testleri:** saçılma bandıyla birlikte ortalama ± standart sapma; tek tek numuneler hariç tutulabilir.
- Excel'e özet aktarımı ve son çalışmalar listesi. Her şey yerel bilgisayarda çalışır.
- **Türkçe ve İngilizce arayüz:** sağ üstteki TR / EN ile istenen anda değiştirilir; açık çalışma olduğu gibi kalır ve
  seçim hatırlanır. Excel özeti de aynı dili kullanır.

## Geçerleme ve Doğrulama

### Laboratuvarın bildirdiği değerlerle karşılaştırma

Analiz, yazarlarının E, akma dayanımı ve UTS değerlerini de bildirdiği yayımlanmış makine dosyaları üzerinde
çalıştırıldı.

![Her numune için laboratuvar değerlerinden mutlak fark](docs/validation-errors.tr.png)

| Büyüklük | Karşılaştırma sayısı | Medyan \|fark\| | En büyük \|fark\| | Referans değerler |
|---|---|---|---|---|
| Elastisite modülü E | 23 | **%0,6** | %18 (Cu `B_02`) | S355 (3) + bakır alaşımları (20) |
| Akma dayanımı R<sub>p0,2</sub> | 20 | **%0,2** | %11 (Cu `B_02`) | bakır alaşımları (20) |
| UTS | 23 | **%0,04** | %0,2 | S355 (3) + bakır alaşımları (20) |

**Bu sayılar nasıl okunmalı**

- İki taraf da aynı ham eğriden yola çıkar; yani burada sınanan, analiz yöntemidir. Bu, malzemenin bağımsız bir ölçümü
  değildir.
- Otomatik E aralığı kısmen bu dosyalara bakılarak seçildi (o değişiklikten önceki medyan E hatası: %2,9); dolayısıyla
  bu dosyalar kör test sayılmaz.
- 23 hesabın hepsi tam eğriyi kullanır: ekstensometre verisi, ekstensometre çıkarıldıktan sonra travers sütunuyla
  sürdürülür. Yalnızca ekstensometre sütunu kullanılırsa tepe kuvveti veride yer almaz ve UTS %6–48 düşük çıkar;
  uygulama bu konuda uyarır.
- S355 için laboratuvar R<sub>p0,2</sub> yerine üst akma dayanımını bildiriyor; bu yüzden S355 akma satırında yok.

### Veri setleri

| Veri seti | Kullanım amacı | Sonuç |
|---|---|---|
| S355 çeliği, 3 numune ([Zenodo 6778336](https://doi.org/10.5281/zenodo.6778336)) | Laboratuvarla karşılaştırma | Yukarıdaki tabloda |
| KupferDigital döküm bakır alaşımları, 20 numune ([Zenodo 10820299](https://doi.org/10.5281/zenodo.10820299)) | Laboratuvarla karşılaştırma | Yukarıdaki tabloda |
| Polimer, tek dosyada 5 numune ([Zenodo 11393042](https://doi.org/10.5281/zenodo.11393042)) | Dosya okuma | UTS dosyadakiyle aynı (39,8–40,1 MPa). **E fazla yüksek** (aşağıya bakın) |
| 9 boşaltma döngülü bakır ([Zenodo 17486793](https://doi.org/10.5281/zenodo.17486793)) | Dosya okuma | E 111 GPa, bakır için makul; karşılaştırılacak laboratuvar değeri yok |
| 25 °C ve 300 °C'de Eurofer97 ([Zenodo 21239964](https://doi.org/10.5281/zenodo.21239964)) | Dosya okuma | Dayanım değerleri okunuyor; **E kullanılamaz** (aşağıya bakın) |
| Al 6061-T651, 19 numune ([Mendeley rd6jm9tyb6](https://doi.org/10.17632/rd6jm9tyb6.2)) | El kitabı değerlerine göre makullük | E 55–71 GPa, ortalama 64 (el kitabı 68,9); R<sub>p0,2</sub> 240–302 MPa (276); UTS 266–331 MPa (310) |
| QP1000 çeliği, 3 yön ([Zenodo 14609769](https://doi.org/10.5281/zenodo.14609769)) | Makullük | E 201–206 GPa; R<sub>p0,2</sub> 735–775 MPa; UTS 1077–1085 MPa |

En üstteki ekran görüntüsü, setindeki daha temiz eğrilerden biri olan Al 6061-T651 numunesi `T_020_I_1`'i gösterir.

Veri setleri CC BY 4.0 lisansıyla yayımlanmıştır. Ham dosyalar bu depoda tutulmaz.

### Zayıf kaldığı durumlar

| Durum | Ne oluyor | Ne yardımcı olur |
|---|---|---|
| Bakır alaşımı CuZn21Si3P (`B_01`, `B_02`) | Eğri baştan itibaren bükülüyor: E 104–106 yerine 86 GPa çıkıyor, bu yüzden R<sub>p0,2</sub> %11 fazla yüksek | Laboratuvarın E değeri girildiğinde R<sub>p0,2</sub> 334 ve 351 MPa (laboratuvar: 334 ve 352) |
| Al 6061-T651 | E yaklaşık 5 GPa (bir standart sapma) saçılıyor ve ortalaması el kitabı değerinin %7 altında; gerinim (DIC) sinyali gürültülü | Bilinen bir E girmek |
| Yalnızca travers uzaması (S355) | Makine de esnediği için E, 196–199 yerine yaklaşık 7 GPa çıkıyor; uygulama uyarıyor | Bilinen bir E girmek ya da ekstensometre verisi kullanmak |
| Eurofer97 | İlk ~170 MPa boyunca gerinim artmıyor; bu yüzden E 115 GPa (25 °C) ve 31 GPa (300 °C) çıkıyor | Bilinen bir E girmek |
| Polimerler | E 3,1–8,2 GPa; dosyada bildirilen 1,1–2,1 GPa. Polimerler için ISO 527 gerinim aralığı gerekir | Kapsam dışı: araç metaller içindir |

### Yanıtı bilinen verilerle doğrulama

Parametreleri bilinen yapay eğriler (E = 200 GPa, Ludwik σ₀ = 300 MPa, K = 600 MPa, n = 0,4), gürültü ve çene kayması
eklenmiş halleriyle birlikte otomatik testlerin parçasıdır; parametreler %1–5 içinde geri bulunur. 300'den fazla test
(pytest, Vitest, Playwright) her push'ta GitHub Actions üzerinde çalışır.

Ayrıntılar, numune bazında sonuçlar ve betikler (İngilizce): [validation/robust](validation/robust/README.md)
(laboratuvarla karşılaştırma) ve [validation](validation/README.md) (el kitabıyla karşılaştırma). Boyun verme sonrası
kısım ayrıca, test ANSYS'te [SimLink](https://github.com/burakkenn/simlink/blob/master/README.tr.md) ile simüle
edilerek kontrol edilir.

## Kurulum

**Gereksinimler**

| | |
|---|---|
| İşletim sistemi | Windows 10/11 (yalnızca Windows'ta geliştirildi ve test edildi) |
| Python | 3.14 (geliştirmede ve CI'da kullanılan sürüm; daha eski sürümler denenmedi) |
| Tarayıcı | Uygulama penceresi için Microsoft Edge; Edge yoksa varsayılan tarayıcı kullanılır |
| Python paketleri | numpy, scipy, pandas, openpyxl, FastAPI, uvicorn, python-multipart ([requirements.txt](requirements.txt)) |
| Gerekmeyenler | ANSYS (yalnızca dışa aktarılan tabloyu kullanmak için) ve Node.js (derlenmiş arayüz depoda hazır) |

PowerShell'de:

```powershell
git clone https://github.com/burakkenn/materialfit.git
cd materialfit
py -3.14 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

Uygulamayı kendi penceresinde başlatmak için:

```powershell
.venv\Scripts\pythonw launcher.pyw
```

Pencere kapatılınca yerel sunucu da durur. Alternatif olarak `.\MaterialFit.bat` uygulamayı konsolla başlatır ve
tarayıcıda http://127.0.0.1:8502 adresini açar. Günlük (log) dosyaları `%LOCALAPPDATA%\MaterialFit\` klasöründedir.

## Kullanım

Uygulama Türkçe açılır; İngilizce için sağ üstteki **EN** düğmesine tıklayın. Kendi veriniz olmadan denemek için
**Örnek veriyle dene** düğmesine tıklayın (yapay bir çelik eğrisi).

1. **Veriyi yükleyin.** Tek bir dosya ya da birkaç tekrar testini birlikte bırakın.
   - *Kuvvet–Uzama:* sütunları seçin, kesit alanı A₀ (mm²) ve ölçü boyu L₀ (mm) değerlerini girin.
   - *Gerilme–Gerinim:* gerilme MPa cinsinden; yüzde olarak verilmiş gerinim algılanır ve dönüştürülür.
   - Test sırasında ekstensometre çıkarıldıysa *Devam sütunu* altında travers yer değiştirmesini seçin.
   - Kopma sonrası veri otomatik kesilir.
2. **Elastik bölgeyi kontrol edin.** E doğrusu eğrinin doğrusal kısmını izlemiyorsa aralığı kaydırın ya da bilinen bir
   E girin.
3. **Sonuçları inceleyin:** parametreler, gerçek gerilme–gerinim eğrisi, pekleşme modeli uyarlamaları ve UTS sonrası
   tahmin. Ölçüldüyse Z'yi girin.
4. **ANSYS'e aktarın.** Workbench CSV dosyasını indirip *Engineering Data → Plasticity → Multilinear Isotropic
   Hardening* içine yapıştırın ya da APDL komutlarını kopyalayın. Engineering Data'daki gerilme birimi **MPa**
   olmalıdır. Tablo 1,0 plastik gerinime kadar gider; UTS sonrasındaki satırlar tahmin olarak işaretlenir.

## Sınırlamalar

- Ölçülen gerçek gerilme–gerinim eğrisi boyun vermeye (UTS) kadar geçerlidir. Sonrası tümüyle Swift–Voce tahminidir.
- Bridgman düzeltmesi yuvarlak çubuklar için geliştirilmiştir; yassı numunelerde yaklaşıktır.
- Travers verisinden bulunan E çoğunlukla fazla düşüktür. E 40–450 GPa dışındaysa uygulama uyarır.
- Poisson oranı bu verilerden bulunamaz; elle girilir (varsayılan 0,30, en fazla 0,49).
- %0,2 plastik gerinimden önce kopan gevrek malzemelerde yalnızca E, UTS ve uzama verilir, plastisite tablosu verilmez.
- En az 20 veri noktası gerekir.
- Johnson–Cook gibi gerinim hızına veya sıcaklığa bağlı bir model yoktur; bunun için başka testler gerekir.

## Geliştirme

Hesaplar `materialfit/` paketindedir ve arayüzden bağımsızdır (giriş noktası `materialfit.pipeline.analyze`). `server/`
bir FastAPI sunucusu, `web/` ise Svelte 5 arayüzüdür. Kullanıcıların Node.js'e ihtiyaç duymaması için derlenmiş arayüz
`web/dist/` depoya eklenir.

```powershell
npm --prefix web install
```

Geliştirme sunucusu (iki terminal):

```powershell
.venv\Scripts\python -m uvicorn server.main:app --port 8599
npm --prefix web run dev
```

Testler (uçtan uca testten önce arayüzü derleyin; bu test Edge kullanır):

```powershell
.venv\Scripts\pytest -q
npm --prefix web test
npm --prefix web run build
npm --prefix web run e2e
```

### Dokümantasyon

Bu sayfanın İngilizcesi (`README.md`, varsayılan) ve Türkçesi (`README.tr.md`) vardır. İkisini aynı commit'te
değiştirin. Bölümleri, tabloları, sayıları, komutları veya görselleri artık eşleşmiyorsa ya da bir bağlantı veya görsel
eksikse `tests/test_readme.py` hata verir. Yazı içeren görseller çift olarak tutulur: `name.png` (İngilizce) ve
`name.tr.png` (Türkçe).

### Diller

Arayüzün, iletilerin ve Excel özetinin bütün metinleri tek dosyadadır: `i18n/en.json`. Türkçe metin anahtar, İngilizce
metin değerdir. Yeni bir metin eklemek için metni kodda Türkçe yazın (arayüzde `t('…')`, sunucu iletilerinde düz metin)
ve İngilizce satırını bu dosyaya ekleyin. Çeviri eksikse testler hata verir ve metni belirtir. Cümle içindeki değerler
`{name}` biçiminde yazılır. Çeviri yalnızca metin gösterilirken yapılır; bu yüzden hesaplar, birimler ve dosya okuma
dilden etkilenmez.

`docs/` içindeki tasarım notları Türkçedir.
