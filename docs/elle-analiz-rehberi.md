# Elle analiz rehberi: delikli plaka (Workbench)

Bu rehberdeki problem SimLink'in "Delikli plaka" şablonunun çözdüğü problemin aynısı. Amaç şu:

1. Aynı analizi Workbench'te **kendi ellerinle** kurmak,
2. Sonucunu SimLink'inkiyle ve el formülüyle karşılaştırmak,
3. Böylece SimLink'in arkada ne yaptığını gerçekten anlamak.

> ⚠️ Menü adları ANSYS sürümüne göre biraz değişebilir; bu rehber 2026 R1 için yazıldı ama
> her tıklamayı senin ekranında doğrulayamadım. Bir şey bulamazsan ekran görüntüsü at, beraber bakarız.
> Lisans için **İTÜ VPN açık olmalı**.

## Problem

| | Değer |
|---|---|
| Plaka genişliği W | 50 mm |
| Plaka uzunluğu L | 200 mm |
| Kalınlık t | 5 mm |
| Delik çapı d | 10 mm (ortada) |
| Çekme kuvveti F | 10 000 N (10 kN) |
| Malzeme | Çelik, E = 210 000 MPa, ν = 0.3 |

**Aradığımız:** deliğin kenarındaki en büyük gerilme (σ_max) ve gerilme yığılma katsayısı
**Kt_net = σ_max / σ_net**. Burada σ_net = F / ((W − d)·t) = 10 000 / (40·5) = **50 MPa**.

**El formülü (Heywood):** Kt_net = 2 + (1 − d/W)³ = 2 + 0.8³ = **2.512**
→ beklenen σ_max ≈ 2.512 · 50 ≈ **125.6 MPa**.

## Neden çeyrek model?

Plaka hem sağ–sol hem üst–alt yönünde simetrik. Simetrik bir şeyin yarısı, öbür yarısıyla
aynı davranır. Bu yüzden sadece **sağ üst çeyreği** çiziyoruz ve kestiğimiz kenarlara
"bu kenar simetri çizgisi" diyoruz. Model 4 kat küçülür, ağı delik çevresinde çok daha
sık yapabiliriz. SimLink de tam olarak bunu yapıyor.

Çeyrek: x = 0…100 mm (L/2), y = 0…25 mm (W/2). Deliğin merkezi orijinde, yarıçapı 5 mm.

## Adım 1: Proje

1. Workbench'i aç. Soldaki **Toolbox → Analysis Systems → Static Structural**'ı sürükleyip
   ortadaki **Project Schematic**'e bırak.
2. **Geometry** hücresine **bir kez tıkla** (açma). Sağdaki **Properties** panelinde
   **Advanced Geometry Options → Analysis Type**'ı **2D** yap.
   *Neden:* Plakanın kalınlığı boyunca gerilme değişmiyor (ince plaka), 2D yeterli ve çok
   daha hızlı. Bunu geometriyi açmadan **önce** yapmak gerekiyor; sonradan değişmiyor.

## Adım 2: Malzeme

1. **Engineering Data**'yı çift tıkla. Varsayılan **Structural Steel**'in Young's Modulus'u
   200 GPa. Bunu **210 000 MPa** yap; Poisson oranı 0.3 kalsın.
   *Neden:* SimLink'te E = 210 000 kullandık. Kt'yi E etkilemez ama yer değiştirme (u_end)
   karşılaştırması için aynı olmalı.
2. Üstteki **Project** sekmesine dön.

## Adım 3: Geometri (DesignModeler)

Parametre yapmak DesignModeler'da en kolayı. **Geometry**'ye sağ tıkla →
**New DesignModeler Geometry**. Birim sorarsa **Millimeter**.

1. **XYPlane** seç, **Sketching** sekmesine geç.
2. **Rectangle**: köşesi orijinde olan, 100 × 25 mm'lik dikdörtgen çiz.
   (Dimensions → Horizontal ile 100, Vertical ile 25 ver.)
3. **Circle**: merkezi orijinde, yarıçapı 5 mm olan daire çiz (Dimensions → Radius = 5).
4. Dairenin dikdörtgen dışında kalan kısmı önemli değil; yüzeyi oluştururken çıkaracağız.
5. **Concept → Surfaces From Sketches** → sketch'i seç → **Generate**. Daire içindeki
   bölge boşluk olarak kalmalı. Kalmadıysa önce dikdörtgenden yüzey yap, sonra
   **Create → Boolean → Subtract** ile daireden yaptığın yüzeyi çıkar.
6. **Parametre:** sketch'teki **yarıçap ölçüsünü** seç, Details'te adının yanındaki kutuya
   tıkla, **P** harfi çıksın. Adını `R_hole` koy.
   *Neden:* Bu kutu, ölçüyü Workbench'in parametre tablosuna gönderir. Adım 8'de deliği
   bu tablodan değiştireceğiz.
7. DesignModeler'ı kapat.

## Adım 4: Mechanical'da model ayarları

**Model**'i çift tıkla (Mechanical açılır).

1. Ağaçta **Geometry**'yi seç → Details'te **2D Behavior = Plane Stress**.
   *Neden:* İnce plakada kalınlık yönünde gerilme sıfır kabul edilir (düzlem gerilme).
2. Geometry altındaki yüzeyi seç → **Thickness = 5 mm**, malzeme **Structural Steel**.

## Adım 5: Ağ (mesh)

1. **Mesh**'i seç → Details: **Element Order = Quadratic**. 8 düğümlü eleman olur;
   SimLink'in kullandığı PLANE183 bu.
2. Mesh'e sağ tık → **Insert → Sizing** → **deliğin yayını** (kenar) seç → Element Size
   **0.3125 mm** (= d/32).
   *Neden:* Gerilme deliğin kenarında tepe yapıyor ve orada hızla değişiyor. Kaba ağ tepeyi
   "düzleştirir" ve Kt'yi düşük gösterir. SimLink'te önce d/8 denedim, Kt %10 düşük çıktı.
3. Mesh → **Insert → Sizing** → **yüzeyi** seç → Element Size **1.25 mm** (= W/40).
4. Mesh'e sağ tık → **Generate Mesh**. Delik çevresinde sık, uzakta seyrek bir ağ görmelisin.

## Adım 6: Sınır şartları ve yük

1. **Static Structural**'a sağ tık → **Insert → Displacement** → **sol kenarı (x = 0)** seç →
   X Component = **0**, Y Component = **Free**.
   *Neden:* Bu kenar plakanın ortası. Simetriden dolayı orası sağa–sola kayamaz ama
   yukarı–aşağı serbest.
2. Tekrar **Displacement** → **alt kenarı (y = 0, delikten sağa doğru olan çizgi)** seç →
   X = **Free**, Y = **0**.
   *Neden:* Bu kenar da plakanın yatay orta çizgisi; aşağı–yukarı kayamaz.
3. **Insert → Force** → **sağ kenarı (x = 100)** seç → Define By: Components →
   X Component = **5000 N**.
   *Neden 5000 N ve 10 000 değil:* Çeyrek modelin sağ kenarı plakanın genişliğinin sadece
   yarısı (25 mm). Kuvvetin yarısı bu kenardan, öbür yarısı simetrik öbür çeyrekten geçiyor.
   Kontrol: 5000 N / (25 mm · 5 mm) = 40 MPa = 10 000 / (50 · 5). Aynı gerilme.

## Adım 7: Çöz ve oku

1. **Solution**'a sağ tık → **Insert → Stress → Normal**, Orientation = **X Axis**.
   *Neden X:* Plaka X yönünde çekiliyor; deliğin tepesindeki kritik gerilme X yönünde.
   (Von Mises de bakabilirsin ama Kt tanımı normal gerilmeyle yapılır.)
2. **Solve**. Normal Stress'in **Maximum** değerini oku. Yeri deliğin **tepesi**
   (x = 0, y = 5 mm) olmalı.
3. Kt_net = Maximum / 50. Beklenen ~2.50–2.52.

**Ağ kontrolü (SimLink de yapıyor):** iki Sizing değerini de yarıya indir (0.15625 ve 0.625),
tekrar çöz. Maximum %2'den az değiştiyse ağ yeterli. Daha çok değiştiyse ağ hâlâ kaba.

## Adım 8: Design Points ile tarama (d = 5 … 25 mm)

1. Normal Stress'in Details'inde **Maximum**'un yanındaki kutuya tıkla (**P**). Artık hem
   girdi (R_hole) hem çıktı (σ_max) parametre.
2. Project ekranına dön; **Parameter Set** kutusunu çift tıkla.
3. Alttaki **Table of Design Points**'e satır ekle: R_hole = **2.5, 5, 7.5, 10, 12.5**
   (yani d = 5, 10, 15, 20, 25 mm).
4. Üst menüden **Update All Design Points**. Her satır sırayla çözülür (birkaç dakika).
5. Her satır için Kt_net = σ_max / σ_net hesapla. σ_net her d için farklı:
   σ_net = 10 000 / ((50 − d) · 5).

## Adım 9: Karşılaştır

SimLink sütunu 3 Aralık 2026'daki ilk çalıştırmadan; Workbench sütununu sen doldur.

| d [mm] | d/W | σ_net [MPa] | Heywood Kt | SimLink Kt | Workbench Kt (sen) | Fark % |
|---|---|---|---|---|---|---|
| 5  | 0.1 | 44.44 | 2.729 | 2.716 | | |
| 10 | 0.2 | 50.00 | 2.512 | 2.516 | | |
| 15 | 0.3 | 57.14 | 2.343 | 2.357 | | |
| 20 | 0.4 | 66.67 | 2.216 | 2.245 | | |
| 25 | 0.5 | 80.00 | 2.125 | 2.172 | | |

**Ne bekliyoruz?**
- Workbench ile SimLink arasında fark **%1'in altında** olmalı. Aynı eleman, aynı ağ
  boyutu, aynı model; ikisi de ANSYS'in aynı çözücüsünü kullanıyor.
- Heywood'la fark d/W büyüdükçe artıyor (d/W = 0.5'te ~%2). Bu bir hata değil:
  Heywood yaklaşık bir formül ve büyük deliklerde zayıflıyor. Daha hassas Peterson
  formülü bu bölgede ANSYS'e daha yakın.

## Sonra ne?

Bunu bitirdiğinde aynı çalışmayı **kendin tasarladığın** bir taramayla yap. Örneğin
kalınlık ve delik çapını birlikte tara (SimLink 2 parametreye kadar destekliyor) ve
sonucu bir grafikte yorumla. Staj başvurularında anlatacağın kısım bu olacak:
"Python ile otomatikleştirdim, elle doğruladım, el formülünün nerede zayıfladığını gösterdim."
