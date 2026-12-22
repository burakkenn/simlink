# MaterialFit'i SimLink'e katma: tek uygulama (2026-12-21)

Kullanıcı birleşik ekran önizlemesini onayladı ("çok iyi olmuş kanka, tasarım belgesini yaz").
Kullanıcının seçimleri: ad **SimLink**, gezinme **A (iki adım)**.

## Neden
MaterialFit ile SimLink bugün iki ayrı uygulama, iki depo ve iki simge olarak duruyor. Kullanıcı ikisini bu yüzden iki
ayrı iş olarak anlatmak zorunda kalıyor, oysa iş aslında tek bir akış: çekme testi → malzeme modeli → ANSYS
simülasyonu → testle karşılaştırma. Amaç bunu **tek bir ürün, tek bir hikâye** olarak anlatabilmek. Bunun yanında
gündelik kullanım da kolaylaşmalı: malzemeyi yeniden yüklemeden ya da yeniden yazmadan simülasyona geçebilmek.
(Kod tarafında bir yan kazanç da var: iki uygulamada tekrar eden yardımcılar teke iner.)

## Hedefler
- Tek uygulama: adı SimLink, simgesi S. Tek pencere, tek başlatıcı, tek kurulum, tek GitHub deposu (`burakkenn/simlink`),
  tek README çifti (İngilizce + Türkçe).
- Üst çubuk iki adımlı: **1 · Malzeme | 2 · Simülasyon**. Simülasyon seçilince ikinci sırada **Analiz:** Delikli plaka ·
  Çekme numunesi · Çentikli çekme gelir. Geçmiş, TR/EN ve tema bu ortak çubukta durur.
- **Malzeme adımı**, bugünkü MaterialFit ekranıdır. İşlevi değişmez: dosya, numuneler, ortalama, E aralığı, E sabit,
  UTS sonrası, sonuçlar, Excel özeti, Workbench CSV, tablo, APDL. ANSYS olmadan çalışır.
- Malzeme adımına **Simülasyona geç →** düğmesi eklenir ("ANSYS'e aktar" kutusunun en üstüne, dolu ana düğme olarak).
  Basılınca Simülasyon › Çekme numunesi açılır, malzeme hazır gelir.
- Simülasyon'daki Malzeme kartı bir **özete** dönüşür: dosya adı, E, R<sub>p0,2</sub>, UTS, ν ve **Malzeme adımında
  düzenle** düğmesi. Altında tek satır not: "Pekleşme tablosu, numune ölçüleri ve test eğrisi Malzeme adımından geldi."
- Simülasyon, Malzeme adımında **ayarlanan sonucu** kullanır (E aralığı, E sabit, UTS sonrası uzatma, ortalama dahil).
  Ham dosyayı kendi baştan analiz etmez.
- MaterialFit deposu arşivlenir ve README'sine "artık SimLink'in Malzeme adımı" notu yazılır. Git geçmişi SimLink deposunda
  korunur.

## Hedef dışı
- Yeni hesap ya da analiz özelliği yok. Malzeme sonuçları ve simülasyon sonuçları birleştirmeden önceki ile **aynı** çıkmalı.
- Telefon düzeni yok (iki uygulama da masaüstünde kullanılıyor).
- Görsel tasarımda yenilik yok: renkler, yazı tipi ve kartlar SimLink'in bugünkü hâli (iki uygulamada zaten aynı).
- Kapak görselleri, LinkedIn ve GitHub açıklaması bu işin parçası değil; en sonda ayrı bir adım olarak sorulur.

## Kaçınılacaklar (çalışsa bile başarısızlık sayılır)
- Malzeme adımının ANSYS, VPN ya da PyMAPDL istemesi.
- Kullanıcının MaterialFit'teki son çalışmalarının ve ayarlarının (tema, dil, son çalışmalar listesi) kaybolması.
- Simülasyonun ekrandakinden farklı bir malzemeyle çözmesi, yani Malzeme adımında değişen bir ayarın Simülasyon'a
  sessizce yansımaması. Malzeme değişince Simülasyon'daki özet de güncellenmeli. Önceki çözümün sonuçları eski
  malzemeye ait olarak kalır (bugünkü "girdiler değişti" davranışı gibi).
- Test sayısının azalması. İki uygulamanın bütün testleri (pytest, vitest, e2e) birleşik depoda da çalışmalı.

## Yaklaşımlar (kullanıcıyla konuşuldu)
1. **Tek pencere, iki ayrı uygulama:** bir kabuk ve aktarım. Ucuz, ama vitrin yine iki iş kalıyor. Kullanıcının asıl
   isteğini (tek iş olarak anlatmak) karşılamadığı için seçilmedi.
2. **Tamamen tek ürün, ad SimLink:** seçilen. Ad işi zaten anlatıyor (test ile simülasyonu bağlamak), S simgesi ve
   kapağı hazır.
3. **Yeni çatı adı, içeride iki eski ad** ve **tamamen yeni ad**: yeni ad, simge ve vitrin işi gerektirdikleri için
   seçilmedi.

Gezinme için iki taslak gösterildi (tıklanabilir sayfa ile). **A (iki adım)** seçildi, **B (dört düz sekme)** seçilmedi.
A, "önce malzeme, sonra simülasyon" sırasını gösteriyor.

## Kararlaştırılan davranışlar
- **Ortalama:** Malzeme adımında ortalama açıksa simülasyon ortalama malzemeyle çözülür. Karşılaştırmada ortalamaya
  dahil her numunenin kendi test eğrisi çizilir (bugünkü çoklu test eğrisi görünümüyle).
- **Birden çok numune (benim kararım):** ortalama kapalıysa ekranda seçili numune, ölçüleri ve eğrisiyle birlikte
  gider. Ortalama açıksa model, ortalamaya dahil numunelerin **ortalama ölçüleriyle** kurulur. Her numunenin kuvvet–uzama
  eğrisi karşılaştırmada çizilir. Çekme karşılaştırması mühendislik gerilme–gerinimi üzerinden yapıldığı için
  farklı ölçülü numuneler ölçekleme gerekmeden doğru yere düşer (plan yazılırken koddan görüldü; not satırı gerekmez).
- **Numune bilgisi her zaman görünür (benim kararım):** Malzeme adımında küçük bir "Numune bilgisi" bölümü (şekil,
  ölçüler, L₀) veri türünden bağımsız olarak hep durur. Kuvvet–uzama verisinde A₀ ve L₀ buradan okunur, ayrıca
  sorulmaz. Gerilme–gerinim verisinde ise yalnızca simülasyon için kullanılır ve boş bırakılabilir; boşsa
  Simülasyon'da kutular bugünkü "varsayılan — testte yok" etiketiyle gelir. Yeri önizlemeyle gösterilecek.
- **Yeniden açılış (benim kararım):** uygulama, Malzeme adımındaki son çalışmayı (dosya, ayarlar, numuneler) kendiliğinden
  geri yükler. Böylece Simülasyon adımında açılsa bile malzeme hazır olur. Son çalışmalar listesi yine durur.
- **Delikli plaka** değişmez: E ve ν'yü kendi kutularından alır, Malzeme adımını kullanmaz.
- **Çentikli çekme:** malzemeyi de Malzeme adımından alır. Bugün buradaki malzeme çoğunlukla hazır bir Workbench CSV
  tablosu (AP50) ve elle girilen E ile geliyor. Bu yüzden Malzeme adımına **hazır Workbench tablosu yükleme** yolu
  eklenir: tablo + E + ν. Bu yolda MaterialFit'in eğri analizi çalışmaz; özet "Workbench tablosu" olarak görünür.
  Çentikli karşılaştırma testleri (birden çok kuvvet–uzama dosyası) bugünkü gibi Simülasyon'daki karşılaştırma
  kartında kalır.
- **Numune bilgisi** (testteki şekil yuvarlak/yassı, çap ya da genişlik × kalınlık, ölçü boyu L₀): bugün SimLink'in
  Malzeme kartında duruyor. Malzeme adımına taşınır ve oradan Simülasyon'un geometri kutularına bugünkü "testten"
  etiketiyle geçer. MaterialFit'in kuvvet–uzama için zaten istediği A₀ ve L₀ ile birleştirilir; aynı bilgi iki kez
  sorulmaz.
- **Malzeme yokken Simülasyon › Çekme/Çentikli:** özet kartının yerinde "Önce Malzeme adımında bir test ya da tablo
  yükle" yazar, yanında **Malzeme adımına git** düğmesi olur. Çöz bugünkü gibi pasif kalır ve neden pasif olduğu yazar.
- **Geçmiş:** SimLink'in çözüm geçmişi aynen kalır. MaterialFit'in son çalışmalar listesi Malzeme adımının boş
  ekranında kalır.
- **Hangi adımda açılır:** uygulama son kalınan adımda açılır. İlk açılışta Malzeme adımında açılır.

## Kısıtlar
- Windows masaüstü. Başlatıcı `launcher.pyw` görünmez sunucu ve pencere açar. Python 3 + FastAPI, Svelte 5 + Vite.
  `web/dist` depoda tutulur.
- SimLink bugün MaterialFit'in Python paketini `setup_env.py` ile kurulan bir `.pth` dosyası üzerinden kullanıyor
  (`simlink/materials.py`: `materialfit.pipeline.analyze`, `materialfit.io`, `materialfit.ansys_export`). Birleşince
  `materialfit` paketi SimLink deposunun içinde durur, `.pth` gerekmez.
- Tarayıcı belleği (localStorage) adrese ve porta bağlıdır. MaterialFit'in son çalışmaları `127.0.0.1:8502`'de,
  SimLink'inkiler `8602`'de. Birleşik uygulama başka bir portta açılırsa bunlar görünmez olur. Kayıp olmamalı
  (yapanın kararı: örneğin tek seferlik taşıma).
- Ayar dosyaları `%LOCALAPPDATA%\MaterialFit` ve `%LOCALAPPDATA%\SimLink` altında. Birleşik uygulama SimLink'in
  klasörünü kullanır, MaterialFit'in ayarlarını ilk açılışta bir kez alır.
- İki dilli dosyalar: README'ler çift tutulur (`README.md` + `README.tr.md`). `i18n/en.json` iki uygulamada da Türkçe
  metni anahtar alıyor; birleştirmede çakışan anahtarlar aynı çeviriye sahip olmalı ya da ayrılmalı.
- Python dosyalarında CRLF korunur.
- Arayüzde yeni ya da değişen her şey için kodlamadan önce kullanıcıya gerçek görünümlü önizleme gösterilir
  (`C:\claude_code\CLAUDE.md`). Bu belgedeki iki ekran onaylandı. Hazır Workbench tablosu yükleme ve numune bilgisinin
  Malzeme adımındaki yeri kodlanmadan önce ayrıca gösterilir.
  Kullanıcı bu iki önizlemeyi 2026-12-22'de onayladı: `img/2026-12-22-workbench-table-preview.png` ve
  `img/2026-12-22-specimen-info-preview.png`.
- GitHub'a gönderme ve MaterialFit deposunu arşivleme, kullanıcı ayrıca "gönder" dedikten sonra yapılır.

## Yapanın kararına kalanlar
- Git birleştirmesi: iki geçmişi koruyan yöntem (ör. `git subtree add` / `--allow-unrelated-histories` ile alt klasör).
- Klasör düzeni: Python paketi, sunucu yolları (ör. Malzeme uç noktaları `/api/material/...` altında bir router), web
  klasörlerinin nasıl ayrılacağı, ortak yardımcıların (tip, segPill, sym, theme, i18n, format, save, parse) tek kopyaya
  indirilmesi.
- Simülasyon'a malzemenin nasıl aktarılacağı: tarayıcıdaki durumdan sunucuya gönderilen hazır analiz sonucu
  (pekleşme tablosu, E, ν, numune, test eğrileri). Bugünkü `MaterialIn` (`source: test | csv`) yanına üçüncü bir yol
  eklenebilir.
- `validation/`, `samples/`, `docs/img`, `assets` klasörlerinin birleştirilmesi; README test dosyalarının (`test_readme.py`
  iki depoda da var) tek dosyada toplanması.
- Port, başlatıcı, `.bat` ve masaüstü kısayolu (MaterialFit kısayolu kaldırılır ya da SimLink'e yönlenir).
- Çalışma sırası. Önerilen sıra: depo birleştirme + Python testleri → sunucu → arayüz kabuğu (iki adım) → aktarım
  ve özet kartı → Workbench tablosu ve numune bilgisi (önizlemeden sonra) → başlatıcı → README'ler ve ekran
  görüntüleri → (kullanıcı onayıyla) GitHub ve arşiv.

## Bitti sayılması için
- Tek simgeden açılan tek pencerede iki adım çalışıyor.
- **Varsayılan ayarlarla** (E aralığı otomatik, E sabit yok, ortalama yok) Malzeme adımından **Simülasyona geç** ile
  çözülen bir test, bugünkü SimLink'te aynı dosyayla çözülenle aynı sonucu veriyor (bugünkü SimLink yalnızca
  varsayılanları kullanabiliyor). Yassı Al 6061 `T_020_A_1` için en büyük fark %0,14 ve UTS +%0,9 olmalı.
- **Varsayılan olmayan ayarlarla**, simülasyona giden pekleşme tablosu, E ve ν, Malzeme adımında ekranda görünen ve
  Workbench CSV olarak indirilenle birebir aynı (testle kontrol edilir).
- İki uygulamanın bütün eski testleri ve aktarım için yeni testler geçiyor.
- README çifti tek ürünü anlatıyor: önce Malzeme adımı (ANSYS gerekmez), sonra Simülasyon. Ekran görüntüleri yeni
  arayüzden alınmış.
