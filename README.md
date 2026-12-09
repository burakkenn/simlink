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

Masaüstündeki **SimLink** kısayolu kendi penceresinde açar. Arayüz MaterialFit'le aynı
tasarım dilini kullanır (renkler, kartlar, açık/koyu tema). Pencereyi kapatınca arkadaki
sunucu kapanır. Çözüm yarıdayken kapattıysan o pencerenin başlattığı ANSYS de kapatılır.
Konsolla açmak istersen `SimLink.bat` dosyasını kullan.

## Çözüm sırasında

Çöz'e basınca çözüm sunucuda arka planda koşar; sayfada bir şeye dokunmak onu kesmez.
Üst şerit ne olduğunu söyler:

| Şerit | Anlamı |
|---|---|
| Boşta · çözümde İTÜ VPN gerekir | Çalışan bir çözüm yok. ANSYS'in açılıp açılmadığı ancak Çöz'e basınca anlaşılır. |
| ANSYS açılıyor… | Lisans alınıyor (VPN kapalıysa burada hata verir). |
| Çözülüyor · 3/10 | 3 durum bitti. Bitenler tabloda ve grafikte hemen görünür. |
| Durduruluyor… (bu durum bitince) | Durdur'a bastın. O an çözülen durum biter, sonra durur. |
| Bitti / Durduruldu / Hata | Sonuçlar klasöre yazıldı. Durdurulanda çözülmeyen durumlar "hata: Çalışma yarıda kesildi" olur. |

Aynı anda tek çözüm koşar. Çözüm sürerken öbür şablona geçip girdilerine bakabilirsin.

## Şablonlar

| Şablon | Ne çözülüyor | Ana çıktı | Referans | Tolerans |
|---|---|---|---|---|
| Delikli plaka | Ortası delikli plakanın çekilmesi. Çeyrek simetri, PLANE183 düzlem gerilme | Kt_net | Heywood: 2 + (1 − d/W)³ | %3 |
| Çekme numunesi | Yuvarlak numune, boyun verene kadar çekiliyor. Eksenel simetri, MISO plastisite, büyük şekil değiştirme | F_max, kuvvet–uzama eğrisi | Elastik bölgede F = E·A0·ΔL/L0; eğri MaterialFit test eğrisiyle | %2 |
| Çekme numunesi — Yassı | Yassı (levha, ASTM E8) numune. 3B sekizde bir, SOLID185, aynı plastisite ve yükleme; bir Çöz 10–20 dakika | F_max, kuvvet–uzama eğrisi | Elastik bölgede F = E·W·t·ΔL/L0; eğri MaterialFit test eğrisiyle | %2 |

Her şablonun "Model nasıl kuruldu?" kutusu, modeli adım adım anlatır.

Çekme numunesinde "Geometri ve yük" kartının başındaki **Yuvarlak / Yassı** seçimi modelin şeklidir. Malzeme
kartındaki seçim ise testin şekli (kuvveti gerilmeye çevirirken kesit oradan hesaplanır). Testin şekli değişince
model de ona geçer; modeli ayrıca değiştirmek testi etkilemez. Şekiller farklıysa testin çap/genişlik/kalınlık
ölçüleri modele geçmez ("varsayılan — test yassı / yuvarlak").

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
.venv\Scripts\pytest -q                # Python: çekirdek + sunucu
npm --prefix web test                    # arayüz birim testleri
npm --prefix web run build               # önce derle
npm --prefix web run e2e                 # uçtan uca (Edge, sahte ANSYS: VPN gerekmez)
```

ANSYS gerektirmeyen testler her zaman çalışır; ANSYS testleri atlanır. Gerçek ANSYS
testleri için VPN açıkken:

```powershell
$env:SIMLINK_MAPDL = "1"; .venv\Scripts\pytest -m mapdl
```

## Geliştirici notu

Arayüz: Svelte 5 (`web/`), sunucu: FastAPI (`webapi/`). Sunucu derlenmiş `web/dist/`
klasörünü sunar; bu klasör repoda tutulur, kısayol için Node gerekmez. Paket adı `server`
değil `webapi`: MaterialFit'in klasörü Python yolunda olduğu için onun `server` paketiyle
çakışırdı.

```powershell
npm --prefix web install
```

Geliştirme (iki terminal; sahte ANSYS ile):

```powershell
$env:SIMLINK_FAKE_MAPDL = "1"; .venv\Scripts\python -m uvicorn webapi.main:app --port 8651
npm --prefix web run dev
```

Arayüz değişince `npm --prefix web run build` ile `web/dist/` yeniden üretilip commit'lenir.
`SIMLINK_FAKE_MAPDL=1` sadece test içindir: ANSYS yerine el formülüne yakın sayılar üretir.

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
webapi/           sunucu (FastAPI): şablonlar, malzeme, arka plan çözüm işi
  jobs.py         tek çözüm işi: ilerleme, durdurma
  fake.py         testler için sahte ANSYS
web/              arayüz (Svelte 5, MaterialFit tasarımı); dist/ derlenmiş hali
launcher.pyw      masaüstü penceresi
```

## Sınırlar (v1)

- Sadece iki şablon. Çekme şablonunda tarama yok, tek durum çözülür.
- Geometri koddan kurulur; CAD dosyası içe aktarılmaz.
- ANSYS 2026 R1 yolu `simlink/session.py` içinde sabit.
