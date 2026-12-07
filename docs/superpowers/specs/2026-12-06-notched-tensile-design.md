# Çentikli çekme şablonu + "Örnek veri"nin kaldırılması — kısa tasarım

**Neden (kullanıcı, 2026-12-06):** Çentikli numunede ANSYS'in sonucunu gerçek bir testle
karşılaştırabilmek. Kullanıcı İTÜ laboratuvarından veri alamıyor; Claude açık bir kaynak buldu:
Kanvinde & Deierlein, Stanford Blume Center TR145 (AP50 çeliği, Ek A sertleşme tablosu ve Şekil 4.9
çentikli kuvvet–uzama eğrileri). Ayrıca kullanıcı: "Örnek veri tuşunu tüm şablonlardan kaldıralım,
bir şeyleri deneyip anlamama engel oluyor." Veriler bunun yerine kullanıcının kendisinin yükleyeceği
dosyalar olarak repoya konur.

**Görünüm:** kullanıcının onayladığı önizleme (`docs/superpowers/specs/2026-12-06-notched-preview.png`).

## Kullanıcının seçtiği yol: A — ayrı bir "Çentikli çekme" şablonu, çekme şablonuyla kod paylaşır
(B: çekme şablonuna "çentik var mı" ayarı eklemek; C: tamamen ayrı kod — seçilmedi.)

## Davranış
- Üst sekmeler: Delikli plaka / Çekme numunesi / **Çentikli çekme**.
- **Örnek veri tuşu ve arka uçtaki örnek veri yolu her yerden kalkar.** Malzeme kartında yalnız
  "Dosya yükle" kalır; boş durumda "Bir dosya yükle." yazar.
- Çentikli çekme sekmesinde: Malzeme kartı (aynı kart) + yeni **Karşılaştırma testi** kartı +
  Geometri ve yük + Çöz + kuvvet–uzama grafiği + sonuç resimleri.
- **Karşılaştırma testi kartı:** bir veya birden çok kuvvet–uzama dosyası yüklenir (aynı sütun
  düzeninde; Uzama (mm) ve Kuvvet (N) sütunları bir kez seçilir). Altında çentikli numunenin 4 ölçüsü:
  dış çap D, çentik dibi çapı d, çentik yarıçapı r, ölçüm (ekstensometre) boyu Le. Bunlar şablon
  kutularına "testten" etiketiyle geçer; "Çekme miktarı" da test eğrilerinden gelir ("testten").
  Test dosyası yoksa kart boş kalır, şablon yine çözülebilir (karşılaştırma çizilmez).
- Şablon kutuları: D, d, r, Le, Lc (ince bölge boyu), R (geçiş yarıçapı), Dg (tutucu çapı),
  pull (çekme miktarı = ölçüm boyundaki uzama, mm). Lc, R, Dg testte yok → "varsayılan — testte yok".
  Varsayılanlar TR145 numunesi: D 12.7, d 6.35, r 3.18, Le 25.4, Lc 76.2, R 6.35, Dg 25.4, pull 1.0.
- Grafik: x = uzama (mm), y = kuvvet (kN). Test eğrileri kesikli, ANSYS düz ve kalın.
  Altında: "ANSYS tepe kuvveti testlerin ortalamasından %x farklı (testler: a–b kN)".
- Sonuç resimleri: çekme şablonuyla aynı (von Mises, plastik, şekil değiştirme; 3B döndürülmüş).

## Model (Claude'un kararları — kullanıcı "nasıl"ı bıraktı)
- Çekme şablonunun alt sınıfı: aynı malzeme (MISO), PLANE183 eksenel simetri, NLGEOM, yarım boy
  (ortada simetri), deplasman kontrolü, aynı resim çizimi.
- Çentik: ortada, merkezi (d/2 + r, 0) olan r yarıçaplı daire numuneden çıkarılır. r < çentik
  derinliği h = (D−d)/2 ise (U çentik, ör. r = 1.52 mm) daire ile dış yüzey arası dikdörtgen de
  çıkarılır. Orta kusur yok (çentik zaten ortada yerelleştirir).
- Uzama, ekseninde Le/2'deki düğümden ölçülür (×2), laboratuvardaki ekstensometre gibi.
- Yükleme ölçüm boyundaki uzama `pull` değerine ulaşana kadar; eğri orada kesilir. Kırılma
  modellenmez; `pull` testten "kırılma başlamadan önceki son uzama" (her eğride kuvvetin tepe
  değerinin %90'ının üstünde kaldığı en büyük uzama; dosyalar arasında en büyüğü).
- El hesabı referansı (elastik): F = E·ΔL / ∫(dz/A(z)), ölçüm boyu boyunca çentik profiliyle;
  1B çubuk yaklaşımı, tolerans %5 (uyarı amaçlı).
- Karşılaştırma: `peak_diff_pct` = (ANSYS tepe − test tepelerinin ortalaması)/ortalama ×100;
  `test_peak_min/max`.

## Veri dosyaları (`docs/veri/AP50/`)
- `AP50_malzeme.csv` — Workbench formatı (MaterialFit başlıkları), MPa. E = 200 000 MPa, ν = 0.3 elle.
- `AP50_r1.52_test1.csv`, `..._test2.csv`; aynı r3.18 ve r6.35 için. (ABAQUS eğrileri 2026-12-07 kullanıcı kararıyla çıkarıldı: yüklenen her eğri test sayılır.)
  Sütunlar `uzama_mm,kuvvet_N`. Şekil 4.9'dan elle okundu (≈%2 okuma hatası).
- `BENİOKU.md` — kaynak, birim çevirisi, okuma hatası, Şekil 4.9a'daki 0.026"'teki dikey kesik
  çizginin yok sayıldığı, numune ölçüleri.

## Hedef dışı
- Kırılma modeli, çentik ölçüsünü tarama (sweep), test dosyası başlığından ölçü okuma.
