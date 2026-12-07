# Raporu kaydet (PDF / Word) — tasarım

Tarih: 2026-12-07 · Önizleme (onaylandı): `2026-12-07-report-preview.png`

## Amaç
Bir çözüm bitince, o çalışmanın her şeyini tek bir belgede toplamak: birine göstermek, bir rapora ya da CV'ye
eklemek için. Kullanıcı okuldan bağımsız, genel kullanışlılık için istiyor. Biçimi kullanıcı seçer: PDF (her yerde
aynı görünür) ya da Word (sonradan kendi yorumunu ekleyebilir).

## Hedefler
- Çözüm kartında, çözüm bitince (durum "bitti", "durduruldu" ya da "hata" ama klasör var) "Raporu kaydet" tuşu;
  altında küçük açıklama "PDF ya da Word: girdiler, malzeme, ağ, sonuçlar, grafikler ve resimler tek belgede."
- Tuş Windows'un "Farklı kaydet" penceresini açar (MaterialFit'teki `showSaveFilePicker` yolu). Kayıt türü
  listesinde "PDF belgesi (*.pdf)" ve "Word belgesi (*.docx)"; seçilen türde dosya yazılır.
  Önerilen ad: `simlink_rapor_<şablon>_<klasör zaman damgası>.pdf` (ör. `simlink_rapor_cekme_20261207-230002.pdf`).
- Pencere yoksa (Firefox gibi) PDF olarak İndirilenler'e iner. İptal edilirse hiçbir şey olmaz.
- Üç şablonun hepsi: delikli plaka, çekme, çentikli çekme. Çok durumlu çalışmada her durum tabloda bir satır.
- İçerik ve sıra (önizlemedeki gibi), ikisi de aynı içerik:
  1. Başlık: "SimLink raporu — <şablon adı>", tarih, klasör adı.
  2. Numune ve girdiler: parametre adı (Türkçe etiket), değer, birim. Durumdan duruma değişenler "değişken" diye
     işaretlenir, değerleri sonuç tablosunda.
  3. Malzeme (çekme/çentikli): kaynak, E, ν, akma; malzeme eğrisi grafiği.
  4. Ağ yakınsaması: her durum için oturduğu ağ adımı ve son değişim; birinci durumun değer–eleman sayısı grafiği.
  5. Sonuçlar: durum, uyarılar, değişen girdiler, ana çıktılar, referans ve sapma; ana grafik (plaka Kt–d/W +
     Heywood; çekme mühendislik eğrisi + test; çentikli kuvvet–uzama + testler).
  6. Testle karşılaştırma (varsa): uygulamadaki cümlelerin aynısı.
  7. Resimler: her başarılı durumun kontur resimleri (von Mises, plastik, yer değiştirme), etiketli.
  8. Ters çözüm (klasörde `ters_cozum/` varsa): deneme sayısı, en iyi w ve fark, deneme tablosu, eski ve bulunan
     malzeme eğrisi grafiği ve "henüz gerçek bir çekme testiyle doğrulanmadı" notu.
- Rapor yalnızca çalışma klasöründen üretilir; klasör kendi kendine yeter (test eğrileri de `inputs.json`'a yazılır).

## Hedef olmayanlar
- Raporu uygulama içinde gösterme, düzenleme, kapak sayfası, logo, şablon seçimi.
- Eski çalışmaların listesi (rapor şimdilik son çalışma için; kod klasörden çalıştığı için sonra eklenebilir).

## Yöntem (seçilen)
- Tek içerik modeli, iki yazıcı. `simlink/report.py` klasörü okur, blok listesi kurar (başlık, paragraf, tablo,
  resim). Grafikler matplotlib ile açık temalı PNG (uygulamanın seri renkleri).
- Word: `python-docx` (kurulu, kullanıcı izin verdi). PDF: aynı bloklardan HTML (resimler gömülü) → bilgisayardaki
  Edge `--headless --print-to-pdf`; yeni program yok. Edge bulunamazsa anlaşılır Türkçe hata.
- API: `GET /api/run/report?fmt=pdf|docx` son çalışmanın klasöründen üretir.
- Düşünülüp elenenler: yalnız PDF (kullanıcı Word da istedi); Word'ü Office üzerinden PDF'e çevirmek (Office'e
  bağımlı); reportlab (yeni paket, iki ayrı düzen kodu).

## Kısıtlar
- MaterialFit'e dokunulmaz. Arayüz metinleri Türkçe. Testler gerçek ANSYS istemez (sahte çözüm yeter).
- Rapor üretimi sonuçlara asla zarar vermez; hata olursa yalnız tuşun yanında mesaj.

## Uygulayıcıya kalanlar
- Grafik boyutları, tablo biçimleri, sayfa kenar boşlukları; çok durumlu çalışmada resim sayısı sınırı (öneri: ilk 6
  durum, fazlası için "klasörde" notu).
