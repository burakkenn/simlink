# Hasar ve kopma, 1. parça: çatlak başlangıcı (2026-12-13)

Kullanıcı önizlemeyi ve "önce yalnız çatlak başlangıcı" önerisini onayladı ("olur kanka, başla").

## Ne
Çekme, yassı ve çentikli çekmede "Hasar ve kopma" kartı: Kapalı / Testten bul / Elle gir.
- Ölçüt: modeldeki en büyük plastik gerinim (EPPL EQV) ε_f'ye ulaşınca çatlak başlar. Tek sayı, her yerde aynı.
- **Testten bul**: numune testteki kopma uzamasına kadar çekilir, o andaki en büyük plastik gerinim okunur = ε_f
  (tek çözüm yeter; arama yok). Birden çok test: ortalama uzamada, ayrıca en düşük–en yüksek aralık. Tarama yok.
- **Elle gir**: ε_f'ye ulaşana kadar çekilir (gerekirse ek yük adımları); eğri çatlakta biter; uzama, kuvvet, yer yazılır.
  Çentiklide "Çekme miktarı" aşılabilir. Ulaşılamazsa normal sonuç kalır, ulaşılan en büyük gerinim yazılır.

## Yaklaşımlar
1. Kritik plastik gerinim (seçilen): tek çözüm, sağlam. Üç eksenliliği görmez.
2. Üç eksenliliğe bağlı sınır (Rice–Tracey / Johnson–Cook): farklı çentikli en az iki test ister. Sonra.
3. Gurson / eleman silme: eğri de düşer ama ağa bağlı. 2. parça, kullanıcı isterse.

## Benim kararlarım
- Testte kopma noktası mevcut kurallarla: düz numune = ters çözümün durduğu yer, çentikli = "Çekme miktarı" kuralı (%90).
- Kart varsayılan olarak Kapalı; kapalıyken hiçbir çözüm değişmez.

## Gerçek ANSYS denemesi (2026-12-13)
AP50, ε_f = 0.337 yalnız r = 3.18 testlerinden bulundu; diğer çentikler bu sayıyla tahmin edildi:

| r | tahmin | testler | fark | o testlerin kendi ε_f'si |
|---|---|---|---|---|
| 1.52 | 0.645 mm | 0.572–0.610 mm | %+9.3 | 0.307 |
| 6.35 | 1.177 mm | 1.27 mm (ikisi de) | %−7.3 | 0.370 |

Keskin çentik daha küçük ε_f ister (üç eksenlilik): beklenen yön. Çatlak yeri r = 1.52 ve 3.18'de yüzey çıkıyor;
ölçüt yalnız gerinime baktığı için yer güvenilir değil. Yuvarlak çekme (ornek_celik): ε_f = 0.881, geri verince %0.05.

Yassı (varsayılan ölçüler, ornek_celik, ε_f = 0.5): çatlak 12.78 mm, merkezde; 19 dk, hatasız.
