# Yassı çekme numunesi — tasarım

Tarih: 2026-12-09 · Önizleme (onaylandı): `2026-12-09-flat-specimen-preview.png`

## Amaç
Şu an malzeme kartında "Yassı" seçilebiliyor ama çözüm hep yuvarlak (eksenel simetrik) modelle yapılıyor; yassı
bir test yuvarlak bir çubukla karşılaştırılıyor. Yassı (levha, ASTM E8 tipi köpek kemiği) numuneyi kendi
modeliyle çözmek: test eğrisiyle karşılaştırma, rapor ve ters çözüm yassıda da doğru çalışsın. Kullanıcı
okuldan bağımsız, genel kullanışlılık için istiyor. Elde gerçek bir yassı test var: MaterialFit
`validation/raw/al6061/T_020_*` (Al 6061-T651, ASTM E8, t 3,175 · W 12,7 · L0 50,8 mm).

## Hedefler
- **Model (kullanıcı seçti: 3B):** numunenin sekizde biri (üç simetri düzlemi: genişlik, boy, kalınlık
  ortası), katı elemanlar, MaterialFit sertleşme tablosu (MISO), büyük şekil değiştirme (NLGEOM), deplasman
  kontrolü, kuvvet tepeden %2 düşünce biter (yuvarlaktaki gibi; `run_to` ters çözüm modu da aynı).
  Kalınlıkta boyun verebilecek kadar eleman katmanı olmalı (kalınlığın yarısında en az 3 katman).
- Ortada küçük bir kusur (genişlik azalması, varsayılan 0,001) boynun ortada başlaması için.
- Uzama ekstensometre gibi L0 üzerinden (orta eksendeki y = L0/2 noktası); kuvvet = üst yüzey tepkilerinin
  toplamı × 4.
- **Kutular (önizlemedeki gibi):** Ölçü bölgesi genişliği W, Kalınlık t, Ölçü boyu L0, İnce bölge boyu Lc,
  Geçiş yarıçapı R, Tutucu genişliği Wg, Orta kusur (genişlik azalması). Varsayılanlar ASTM E8 levha tipi:
  W 12,5 · t 3 · L0 50 · Lc 57 · R 12,5 · Wg 20 · kusur 0,001.
- Yuvarlakla aynı kontroller: elastik el hesabı F = E·W·t·ΔL/L0 (%2), testle karşılaştırma (akmadan UTS'ye en
  büyük fark ve UTS farkı), resimler (von Mises, plastik, yer değiştirme) aynalanarak tam numune gibi.
- **Arayüz:**
  - "Çekme numunesi" sekmesi tek kalır. "Geometri ve yük" kartının başlığına **Yuvarlak / Yassı** seçimi gelir
    (önizlemedeki gibi). Test dosyası yokken de (Workbench CSV) yassı çözülebilir.
  - **İki seçim ayrı ayar (kullanıcı onayladı, 2026-12-09):** malzeme kartındaki seçim *testin* şekli (kuvvet →
    gerilme çevirisinde kesit alanı buradan); geometri kartındaki seçim *modelin* şekli. Böylece yuvarlak bir
    testin malzemesiyle yassı numune (ya da tersi) çözülebilir ve malzeme bozulmaz.
    - Kolaylık: testin şekli değişince (kullanıcı malzeme kartında değiştirince ya da yeni dosya yüklenince) model
      şekli de ona geçer. Model şeklini değiştirmek testin şeklini hiç değiştirmez.
    - Testin numune ölçüleri yalnızca şekiller aynıysa modele geçer ("testten"). Farklıysa modelin şekle özgü
      kutuları varsayılanda kalır ve "varsayılan — test yuvarlak" / "varsayılan — test yassı" etiketini taşır;
      ortak kutular (L0, Lc, R) yine geçer. Tutucu ölçüsü (çap / genişlik) de şekle özgüdür.
    - Model şekli yalnızca çekme sekmesini etkiler; çentikli ve plaka sekmeleri değişmez.
  - Yassı seçilince kutular yukarıdaki yassı kutular olur. Malzeme kartı "Diğer ölçüler"de test yassıyken "Tutucu
    çapı Dg" yerine "Tutucu genişliği (mm)".
  - Kartın altında not: "Model: yassı numunenin 3B sekizde biri (katı elemanlar). Çözüm yaklaşık X dakika
    sürer; yuvarlakta ~1 dakika." X, gerçek ANSYS'te ölçülen **Çöz'ün tamamı** (ağ adımları dahil) süresidir.
    Bir Çöz bir saati geçerse kullanıcıya sorulur (ağ adımları yassıya göre ayarlanır; 3B'de her inceltme ~8 kat).
  - "Model nasıl kuruldu?" yassı modelin kendi açıklaması.
  - Ters çözüm kartı yassıda çalışır; deneme sayısı yuvarlakla aynı (en fazla 40), kısılmaz. Süre yazısı yassıda
    ölçülen deneme süresinden (2–3 saati geçebilir; kullanıcı uzun süreyi kabul etti).
  - Yuvarlak ve yassının kutu değerleri ayrı saklanır: yuvarlağa dönünce eski yuvarlak değerler durur.
- Rapor: yassı çalışma raporu yuvarlakla aynı bölümler; şablon adı "Yassı çekme numunesi", dosya adı
  `simlink_rapor_yassi_<zaman>.pdf`.
- Ağ yakınsaması kartı yassıda da çalışır (ağ adımları elemanı küçültür).
- Sahte mod (`SIMLINK_FAKE_MAPDL=1`) yassı için de inandırıcı sayılar üretir (testler ve önizleme için).

## Hedef olmayanlar
- Yassı çentikli numune (çentikli çekme yuvarlak kalır).
- Kopma, anizotropi (levhada haddeleme yönü farkı), kalınlıkta kusur.
- Delikli plakaya dokunmak.

## Yöntemler
1. **Ayrı şablon anahtarı (seçilen):** yeni `flat` şablonu (`FlatTensileTemplate`), yuvarlak çekme şablonunun
   ortak işini (adımlar, eğri kesme, testle karşılaştırma, ConvergenceError ile kısmi eğri) paylaşır; model
   kurma, eğri okuma, kesit alanı, doğrulama ve resimler kendi. Arayüzde ayrı sekme yok: "Çekme numunesi"
   sekmesi `tensile` ya da `flat` iken açık görünür; şekil seçimi şablon anahtarını değiştirir. Kutular,
   etiketler ve "testten" bilgileri şablon başına saklandığı için kendiliğinden ayrı kalır.
2. Tek şablon + şekil parametresi: kutular şekle göre değişen tek şablon. Kutu listesi, doğrulama, rapor ve
   ağ kartı her yerde "şekil ne?" diye sormak zorunda; daha karışık.
3. 2B düzlem gerilme modeli: kullanıcı 3B'yi seçti (kalınlıktaki boyun ve ters çözüm için).

## Kabul
- Birim testler (sahte MAPDL) ve e2e: yassı seç → kutular değişir → çöz → sonuç ve rapor.
- **Gerçek ANSYS (VPN):** Al6061 `T_020_A_1` testi, gerçek ölçülerle: elastik kontrol %2 içinde, eğri UTS'ye
  kadar testle karşılaştırılır (sonuç kullanıcıya bildirilir, eşik yok), çözüm süresi ölçülüp nota yazılır;
  resimler tam numune gibi görünür. Tutucu genişliği testte yok: 20 mm "varsayılan — testte yok".
- **Sonra (bu işin dışında, kullanıcı "şimdi değil" dedi):** aynı Al6061 testiyle gerçek ANSYS'te ters çözüm.
  Test en yüksek kuvvetten sonra da ölçülmüş (gerinim %7,5 → %9,9), yani boyun sonrası eğri ilk kez gerçek
  veriyle sınanabilir. Sonuca göre ters çözüm kartındaki "henüz doğrulanmadı" notu yassı için değiştirilir.

## Kurucuya kalanlar
- Eleman tipi (SOLID186 ya da SOLID185 artırılmış gerinim), ağ boyutu ve süpürme yöntemi; kalınlıkta katman
  şartını sağladığı ve ağ adımları yakınsamayı gösterdiği sürece.
- Tutucu bölgesinin boyu ve kusurun biçimi (yuvarlaktaki gibi ortadan geçişe doğru incelen genişlik).
- Ters çözüm deneme süresinin yassıda nasıl gösterileceği (sabit metin ya da ölçülen süreden).

## Sonradan eklenenler (2026-12-09, uygulama sırasında)
- Eleman: **SOLID185 artırılmış gerinim** (KEYOPT(2)=2), 4 düğümlü MESH200 yüzlerinden kalınlığa çekilerek.
  Gerçek ANSYS'te varsayılan ölçülerle en kaba ağda SOLID186 576 s / F_max 13791,2 N; SOLID185 232 s / 13794,5 N
  (%0,02). Ağ adımları arası eleman boyu oranı √2.
- Al6061 `T_020_A_1` kabul çözümü (gerçek ölçüler, Wg 20): **Çöz'ün tamamı 8,8 dakika** (ağ 1 → 2, değişim
  %0,0001), elastik kontrol %0,3, testten en büyük fark (UTS'ye kadar) **%0,14**, UTS farkı **+%0,9**.
  Çelik varsayılan numunede ağ 2 tek başına ~16 dk → nottaki süre "10–20 dakika".
- Ters çözüm süre yazısı: "her deneme yaklaşık 5–10 dakika … yaklaşık 1–2 saat" (gerçek Al6061 denemesi: 11 deneme, 68 dk; ilk tahmin 2–4 saatti).
- `/api/templates` yassıyı en sona koyar (plate, tensile, notched, flat): eski kod şablonları sırayla okuyor.
- Yolda bulunan hata: Edge 158 PDF'i yazmadan dönüyordu; `to_pdf` dosyanın oturmasını bekliyor.
- Gerçek ANSYS ters çözüm (Al6061 T_020_A_1, 2026-12-09): 11 deneme, 68 dk; boyun sonrası testten fark %6,16 → %3,92. %2 sınırının altına inmedi, "henüz doğrulanmadı" notu kalıyor (kullanıcı kararı).
