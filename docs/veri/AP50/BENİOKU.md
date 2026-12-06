# AP50 çeliği — çentikli çekme test verisi

**Kaynak:** A. M. Kanvinde, G. G. Deierlein, *Micromechanical Simulation of Earthquake-Induced
Fracture in Steel Structures*, Blume Center Technical Report 145, Stanford University (2004).
Ek A (sertleşme tablosu), Tablo 4.2, Şekil 4.1, 4.5 ve 4.9.

## Dosyalar
| Dosya | Ne | SimLink'te nereye |
|---|---|---|
| `AP50_malzeme.csv` | Sertleşme tablosu (plastik gerinim, gerçek gerilme MPa) | Malzeme → **Workbench CSV tablosu**, E = **200000** MPa, ν = **0.3** |
| `AP50_r1.52_test1.csv`, `_test2.csv` | r = 1.52 mm (0.06") çentik, iki test | Karşılaştırma testi |
| `AP50_r3.18_test1.csv`, `_test2.csv` | r = 3.18 mm (0.125") çentik, iki test | Karşılaştırma testi |
| `AP50_r6.35_test1.csv`, `_test2.csv` | r = 6.35 mm (0.25") çentik, iki test | Karşılaştırma testi |
| `AP50_r*_abaqus.csv` | Makalenin kendi simülasyonu (ABAQUS) | İstersen karşılaştırmaya ekle |
| `olustur.py` | Okunan sayılar + birim çevirisi; CSV'leri yeniden üretir | — |

Eğri sütunları: `uzama_mm` (ölçüm boyundaki uzama, mm), `kuvvet_N` (N).

## Numune ölçüleri (hepsi için aynı, yalnız r değişir)
- Dış çap D = 12.7 mm (0.5"), çentik dibi çapı d = 6.35 mm (0.25")
- Ölçüm (ekstensometre) boyu = 25.4 mm (1"), çentiğin iki yanını kapsar
- İnce bölge boyu = 76.2 mm (3"), tutucu çapı = 25.4 mm (1")
- Geçiş yarıçapı raporda yok → SimLink'te varsayılan 6.35 mm.
- r = 1.52 mm çentik derinliğinden (3.18 mm) küçük: U şeklinde çentik kabul edildi.

## Dikkat
- Eğriler grafikten **gözle okundu**: ≈ %2 okuma hatası. İki test arasında da ≈ %5 fark var;
  amaç "ANSYS eğrisi iki testin arasında ve ABAQUS eğrisine yakın" olması.
- Şekil 4.9 (a)'da 0.026"'te 5.5'ten 4.0 kips'e inen kısa dikey kesikli çizgi hiçbir eğriye
  bağlanmadığı için yok sayıldı.
- Birimler: 1 ksi = 6.89476 MPa, 1" = 25.4 mm, 1 kip = 4448.22 N. E = 29000 ksi ≈ 200 GPa.
- Kopma ANSYS'te modellenmez; eğrilerin sondaki hızlı düşüşü kopmadır.
