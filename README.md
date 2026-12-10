# SimLink

Python'dan ANSYS'e parametre çalışması. Bir analiz şablonu seçersin, ölçüleri girer ya da
taramak istediğin parametreleri işaretlersin. SimLink modeli **kodla kurar** (PyMAPDL), her
durumu ANSYS'te çözer ve sonucu iki şeyle karşılaştırır:

- **El hesabı:** sonuç bilinen bir formülden ne kadar sapıyor?
- **Ağ kontrolü:** ağı adım adım sıklaştırır (en çok 4 ağ); ana çıktı %2'den az değişince durur.

Çekme numunelerinde sonucu ayrıca **gerçek test eğrisiyle** karşılaştırır, istersen boyun sonrası
eğriyi testten geri bulur (ters çözüm) ve her çözümün **raporunu** PDF/Word olarak kaydeder.

![Delikli plaka taraması](docs/img/plaka-tarama.jpg)

## Gerekenler

- ANSYS (2026 R1 ile denendi). SimLink `C:\Program Files\ANSYS Inc` altındaki en yeni sürümü kendisi
  bulur. Başka bir yere kuruluysa `SIMLINK_ANSYS_EXE` ortam değişkenine `ANSYSnnn.exe` dosyasının tam
  yolunu yaz.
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
| Çentikli çekme | Ortasında çepeçevre çentik olan yuvarlak numune. Eksenel simetri, PLANE183, aynı plastisite; ölçüler taranabilir (ör. çentik yarıçapı r) | Kuvvet–uzama eğrisi, tepe kuvveti | Yüklediğin çentikli test eğrilerinin tepe kuvveti ortalaması ("Karşılaştırma testi" kartı) | %5 |

Her şablonun "Model nasıl kuruldu?" kutusu, modeli adım adım anlatır.

Çekme numunesinde "Geometri ve yük" kartının başındaki **Yuvarlak / Yassı** seçimi modelin şeklidir. Malzeme
kartındaki seçim ise testin şekli (kuvveti gerilmeye çevirirken kesit oradan hesaplanır). Testin şekli değişince
model de ona geçer; modeli ayrıca değiştirmek testi etkilemez. Şekiller farklıysa testin çap/genişlik/kalınlık
ölçüleri modele geçmez ("varsayılan — test yassı / yuvarlak").

**Çekme şablonunun malzemesi** iki yoldan gelir:

- **Ham çekme testi dosyası:** MaterialFit analiz eder; sertleşme tablosu, E ve test eğrisi çıkar.
- **MaterialFit'in Workbench CSV tablosu:** E ve ν'yu sen girersin. Bu yolda test eğrisi
  olmadığı için karşılaştırma grafiği çizilmez.

## Ağ yakınsaması

Her durum önce kaba ağla çözülür, sonra ağ bir adım sıklaştırılıp yeniden çözülür. Ana çıktı (Kt, F_max ya
da tepe kuvveti) iki ağ arasında %2'den az değişince durur; en çok 4 ağ denenir. "Ağ yakınsaması" kartı her
adımın eleman sayısını ve değerini gösterir.

Çekme şablonlarında (yuvarlak, yassı, çentikli) iki yerel değer de izlenir: kuvvetin en yüksek olduğu anda
modeldeki en yüksek von Mises gerilmesi ve en büyük plastik gerinim (boyunda ya da çentik dibinde). Bunlar
kuvvetten daha geç oturur. Çöz yine kuvvete göre durur; yerel değerlerden biri son iki ağ arasında %2'den
fazla değiştiyse kart bunu söyler ve "Ağı bir adım daha sıklaştır" butonu çıkar (yanında tahmini süre).
Butona her basışta oturmamış durumlar bir ağ daha incelir; önceki sonuçlar silinmez, durdurulursa ya da ANSYS
kapanırsa durum önceki ağda kalır. En ince ağ 6. ağdır. 3 ya da daha çok ağ olunca kart, sonsuz ince ağda
tahmini değeri (Richardson) de yazar. Delikli plakada yerel değer yok: Kt zaten delik kenarındaki gerilmedir.

## Ters çözüm (boyun sonrası eğri)

Çekme testi boyun verdikten sonra malzemenin sertleşmesi testten doğrudan hesaplanamaz; MaterialFit o
kısmı tahmin eder. "Boyun sonrası eğriyi testten bul" kartı bu tahmini tek bir ayarla (w) eğip numuneyi
ANSYS'te tekrar tekrar çeker ve kuvvet–uzama eğrisi testin tepeden sonraki kısmına oturunca durur
(ortalama fark %2 altı; en çok 40 deneme). Önce MaterialFit'in kendi eğrisi çözülür; ondan daha kötü bir
eğri asla önerilmez. Bulunan eğriyi "Bu eğriyi kullan" ile Çekme ve Çentikli sekmelerinde kullanabilir ya
da CSV olarak indirebilirsin.

- Önce bir kez **Çöz** gerekir (ölçüler ve ağ oradan alınır) ve test eğrisinde tepeden sonra veri olmalı.
- Süre: yuvarlak numunede ~10–20 dakika, yassıda ~1–2 saat.
- Gerçek testle denendi: Al6061 yassı numune (Mendeley rd6jm9tyb6, T_020_E_2) %4,8 → %0,9. Aynı
  veri setinden A_1 numunesi %6,2 → %3,9'da kaldı (testin sonu muhtemelen çatlak başlangıcı). Yuvarlak
  numunede henüz gerçek testle denenmedi; kart bunu yazar.

## Rapor

Bir çözüm bitince "Raporu kaydet" girdileri, malzemeyi, ağ yakınsamasını, sonuçları, grafikleri,
görüntüleri ve (varsa) ters çözümü tek bir **PDF** ya da **Word** dosyasında toplar. PDF için bilgisayardaki
Microsoft Edge kullanılır.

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
| yerel değer oturmadı | Kuvvet oturdu ama en yüksek gerilme ya da plastik gerinim hâlâ %2'den fazla değişiyor. | Bu yerel sayılara güvenmeden önce "Ağı bir adım daha sıklaştır". |
| referanstan sapma | Sonuç el formülünden toleranstan fazla farklı. | Önce formülün o bölgede geçerli olup olmadığına bak (Heywood büyük d/W'de zayıflar), sonra modele. |

Her çalışma `Belgeler\SimLink\runs\<tarih-saat>_<şablon>` klasörüne yazılır:

- `inputs.json`: girdiler
- `results.csv`: her durum bir satır
- `case_XXX_curve.csv`: eğriler
- `ag_gecmisi.csv`: her ağ adımının eleman sayısı, ana değeri ve (çekmede) yerel değerleri (`seqv_max`, `epeq_max`)
- `case_XXX_<tür>.png`: görüntüler (von Mises, plastik şekil değiştirme, yer değiştirme)
- `ters_cozum/`: ters çözüm yapıldıysa denemeler (`denemeler.csv`) ve bulunan eğri (`egri.csv`)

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
  session.py      ANSYS'i bulur ve başlatır, lisans/VPN hatasını Türkçe söyler
  runner.py       durumları sırayla çözer, ağ yakınsaması + referans kontrolü, klasöre yazar; ağı bir adım sıklaştırır
  meshstats.py    ağ hesapları: değişim, Richardson, sonraki ağın süre tahmini
  calibrate.py    ters çözüm: boyun sonrası eğriyi testten arar
  compare.py      çentikli test eğrilerini okur
  specimen.py     test numunesinin ölçülerini model kutularına doldurur
  pictures.py     sonuç görüntüleri (PyVista)
  report.py       PDF/Word raporu
  sweep.py        parametre ızgarası (en fazla 2 parametre)
  references.py   el formülleri
  materials.py    MaterialFit köprüsü
  cleanup.py      yarım kalan ANSYS süreçlerini kapatır
  templates/      plate.py, tensile.py, flat.py, notched.py
webapi/           sunucu (FastAPI): şablonlar, malzeme, arka plan çözüm işi
  jobs.py         tek çözüm işi: ilerleme, durdurma
  calib.py        ters çözüm işi (arka planda)
  fake.py         testler için sahte ANSYS
web/              arayüz (Svelte 5, MaterialFit tasarımı); dist/ derlenmiş hali
launcher.pyw      masaüstü penceresi
```

## Sınırlar

- Dört şablon. Yuvarlak ve yassı çekmede tarama yok, tek durum çözülür.
- Geometri koddan kurulur; CAD dosyası içe aktarılmaz.
- Kopma ve hasar modellenmiyor: çekme, boyun verme ya da istenen uzamada biter.
- Çöz yalnızca ana çıktıya göre durur; yerel değerler için ağı elle (butonla) sıklaştırırsın, en çok 6. ağa kadar.
