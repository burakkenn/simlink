# SimLink

Python'dan ANSYS'e parametre çalışması. Bir analiz şablonu seçersin, ölçüleri girer ya da
taramak istediğin parametreleri işaretlersin. SimLink modeli **kodla kurar** (PyMAPDL), her
durumu ANSYS'te çözer ve sonucu iki şeyle karşılaştırır:

- **El hesabı:** sonuç bilinen bir formülden ne kadar sapıyor?
- **Ağ kontrolü:** ağı bir kademe sıklaştırınca sonuç değişiyor mu?

![Delikli plaka taraması](docs/img/plaka-tarama.jpg)

## Gerekenler

- ANSYS 2026 R1 (`C:\Program Files\ANSYS Inc\v261`)
- **İTÜ VPN açık olmalı.** Lisans İTÜ sunucusundan geliyor; VPN kapalıyken SimLink
  "ANSYS başlatılamadı. İTÜ VPN açık mı?" der ve hiçbir şey çözmez.
- MaterialFit bu klasörün yanında olmalı (`..\materialfit`): çekme şablonu malzemeyi oradan alıyor.

## Kurulum

```powershell
py -3.14 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python setup_env.py
```

`setup_env.py`, MaterialFit'i bu ortama tanıtır (MaterialFit'in koduna dokunmadan).

## Açmak

Masaüstündeki **SimLink** kısayolu kendi penceresinde açar. Pencereyi kapatınca arkadaki
sunucu kapanır. Çözüm yarıdayken kapattıysan o pencerenin başlattığı ANSYS de kapatılır.
Konsolla açmak istersen `SimLink.bat` dosyasını kullan.

## Şablonlar

| Şablon | Ne çözülüyor | Ana çıktı | Referans | Tolerans |
|---|---|---|---|---|
| Delikli plaka | Ortası delikli plakanın çekilmesi. Çeyrek simetri, PLANE183 düzlem gerilme | Kt_net | Heywood: 2 + (1 − d/W)³ | %3 |
| Çekme numunesi | Yuvarlak numune, boyun verene kadar çekiliyor. Eksenel simetri, MISO plastisite, büyük şekil değiştirme | F_max, kuvvet–uzama eğrisi | Elastik bölgede F = E·A0·ΔL/L0; eğri MaterialFit test eğrisiyle | %2 |

Her şablonun "Model nasıl kuruldu?" kutusu, modeli adım adım anlatır.

**Çekme şablonunun malzemesi** iki yoldan gelir:

- **Ham çekme testi dosyası:** MaterialFit analiz eder; sertleşme tablosu, E ve test eğrisi çıkar.
- **MaterialFit'in Workbench CSV tablosu:** E ve ν'yu sen girersin. Bu yolda test eğrisi
  olmadığı için karşılaştırma grafiği çizilmez.

## Sonuç tablosunu okumak

| Durum | Anlamı |
|---|---|
| tamam | Çözüldü. |
| geçersiz | Girdi fiziksel olarak anlamsız (ör. delik plakadan geniş); ANSYS'e hiç gönderilmedi. |
| hata | Bu durum çözülürken bir şey patladı; diğer durumlar etkilenmez. ANSYS tamamen kapandıysa kalan durumlar da "hata" olur. |
| yakınsamadı | Çözücü sonuna kadar gidemedi; çözülebilen kısım (eğri) yine kaydedilir. |

| Uyarı | Anlamı | Ne yapmalı |
|---|---|---|
| ağ yetersiz | Ağı sıklaştırınca ana çıktı %2'den fazla değişti. | Sonuca güvenme. Bu durum ağ boyutuna duyarlı (ör. çok küçük delik). |
| referanstan sapma | Sonuç el formülünden toleranstan fazla farklı. | Önce formülün o bölgede geçerli olup olmadığına bak (Heywood büyük d/W'de zayıflar), sonra modele. |

Her çalışma `Belgeler\SimLink\runs\<tarih-saat>_<şablon>` klasörüne yazılır:

- `inputs.json`: girdiler
- `results.csv`: her durum bir satır
- `case_XXX_curve.csv`: eğriler

## Elle doğrulama

[docs/elle-analiz-rehberi.md](docs/elle-analiz-rehberi.md): delikli plakayı Workbench'te adım
adım kendin çözüp SimLink'le karşılaştırman için.

## Testler

```powershell
.venv\Scripts\pytest
```

ANSYS gerektirmeyen testler her zaman çalışır; ANSYS testleri atlanır. Gerçek ANSYS
testleri için VPN açıkken:

```powershell
$env:SIMLINK_MAPDL = "1"; .venv\Scripts\pytest -m mapdl
```

## Klasör yapısı

```
simlink/
  session.py      ANSYS'i başlatır, lisans/VPN hatasını Türkçe söyler
  runner.py       durumları sırayla çözer, ağ + referans kontrolü, klasöre yazar
  sweep.py        parametre ızgarası (en fazla 2 parametre)
  references.py   el formülleri
  materials.py    MaterialFit köprüsü
  cleanup.py      yarım kalan ANSYS süreçlerini kapatır
  templates/      plate.py, tensile.py
app.py            arayüz (Streamlit)
launcher.pyw      masaüstü penceresi
```

## Sınırlar (v1)

- Sadece iki şablon. Çekme şablonunda tarama yok, tek durum çözülür.
- Geometri koddan kurulur; CAD dosyası içe aktarılmaz.
- ANSYS 2026 R1 yolu `simlink/session.py` içinde sabit.
