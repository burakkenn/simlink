# SimLink arayüzü: MaterialFit görünümüne geçiş (tasarım)

Tarih: 2026-12-05 · Önceki tasarım: [2026-12-03-simlink-design.md](2026-12-03-simlink-design.md)

## Niyet

SimLink'in Streamlit arayüzü, MaterialFit'le **aynı teknikle (Svelte 5 + FastAPI) ve aynı
görünümle** yeniden yazılır. Kullanıcının istediği:

- İki uygulama aynı aileden görünsün: özgeçmişte ve stajda bir set olarak gösterilecek.
- MaterialFit → SimLink veri akışına (v2 ters kalibrasyon) hazır bir zemin olsun.

Teknik kazanç: Streamlit herhangi bir girdiye dokunulduğunda bütün betiği baştan çalıştırıyor.
Bu, çözüm sırasında "çalışma yarıda kesildi" sorununun kaynağıydı. Yeni yapıda çözüm sunucuda
arka plan işi olarak koşar; ekranda bir şeye dokunmak onu kesmez.

## Hedefler

- MaterialFit'in tasarım dili birebir uygulanır: `tokens.css` renkleri, açık/koyu tema düğmesi,
  Manrope + JetBrains Mono, kartlar, üst şerit, Plotly "D" grafik stili.
- v1'in bütün işlevleri korunur:
  - iki şablon,
  - malzemenin iki kaynağı,
  - en fazla 2 parametreli tarama,
  - durum / uyarı tablosu, grafikler, CSV indirme,
  - Türkçe VPN hatası,
  - pencere kapanınca ANSYS temizliği.
- Çözüm ilerlemesi canlı gösterilir: kaçıncı durum çözüldü ve o ana kadarki sonuç satırları.
- **Durdur** düğmesi: o anki durum bitince çalışmayı durdurur. Kalan durumlar mevcut
  `STOPPED_MSG` ile "hata" olarak işaretlenir, klasöre yazılır.

## Hedef dışı

- MaterialFit ile tek uygulamada birleştirme.
- Ortak bir bileşen paketi kurmak.
- Geçmiş çalışmaları listeleme ekranı.
- Yeni şablon, çekmede tarama.
- Çok kullanıcılı / uzaktan erişim.

## Yapılmaması gerekenler

- **MaterialFit'in koduna dokunmak.** Gereken bileşenler ve stiller SimLink'e kopyalanır.
- **Python çekirdeğinin davranışını değiştirmek.** `runner`, `templates`, `materials`, `session`
  ve `cleanup` aynı kalır. Tek istisna: runner'a durdurma kancası eklenebilir.
- Aynı anda iki ANSYS çözümü başlatmak.

## Yaklaşımlar

| | Yaklaşım | Artısı | Eksisi |
|---|---|---|---|
| **A (seçilen)** | Svelte + FastAPI ile baştan, MaterialFit bileşenleri kopyalanarak | Birebir aynı görünüm; yeniden çalışma sorunu kalkar; canlı ilerleme; v2'ye hazır | Büyük iş; Streamlit arayüzü ve AppTest testleri atılır |
| B | Streamlit'te kalıp tema + CSS | Birkaç saat | %80 benzer; Streamlit hissi ve kesinti kökü kalır |

Kullanıcı A'yı seçti (2026-12-05).

Mevcut sürüm GitHub'a gönderilmeyecek; yerel git geçmişi (a8acc7a) yedek olarak yeter.

## Görünüm

MaterialFit iskeleti: en fazla 1280 px genişlik, üstte şerit, altında sol ana alan + sağda
300 px'lik sütun. 1100 px altında tek sütun.

```
┌ SimLink ─ [Delikli plaka | Çekme numunesi] ───── ● ANSYS: hazır / çözülüyor 3/10 ─ ◐ ┐
├──────────────────────────────────────────────┬─────────────────────────────┤
│ [Malzeme kartı] (yalnız çekmede)             │ Özet kartı                  │
│   Dosya yükle / Örnek veri / Workbench CSV   │   n/N tamam, uyarı sayısı,  │
│   sütunlar, veri türü, A0, L0, ν             │   ana çıktı (Kt veya Fmax)  │
│ [Geometri ve yük kartı]                      │   klasör yolu, CSV indir    │
│   parametre kutuları + "Model nasıl kuruldu?"│ [Çöz] / [Durdur]            │
│ [Tarama kartı] (yalnız plakada)              │   ilerleme çubuğu           │
│   parametre seç (≤2), başlangıç/bitiş/adım,  │                             │
│   "toplam N durum"                           │                             │
│ [Grafik kartı]                               │                             │
│   Kt–d/W + Heywood  |  kuvvet–uzama + test   │                             │
│ [Sonuç tablosu kartı]                        │                             │
│   durum çipleri, uyarılar, sayılar mono font │                             │
└──────────────────────────────────────────────┴─────────────────────────────┘
```

Renkler:

- ANSYS çizgisi `--series-1` (MaterialFit vurgu rengi), referans/test çizgisi gri kesikli.
- Durumların renkleri temadan gelir:
  - tamam: vurgu tonu
  - geçersiz: gri
  - hata: kırmızı
  - yakınsamadı: turuncu

Sayılar `fmt` kuralıyla yazılır: 39740, 3.974e+04 değil.

## Mimari

```
simlink/          (Python çekirdeği, değişmez)
server/
  main.py         FastAPI: create_app(mapdl_factory=..., out_root=...)
  jobs.py         tek arka plan işi: thread, durum, ilerleme, durdurma
  serialize.py    CaseResult / Material → JSON
  settings.py     tema ayarı (%LOCALAPPDATA%\SimLink\settings.json)
web/              Svelte 5 + Vite + TS; dist/ repoda tutulur
launcher.pyw      uvicorn'u başlatır (Streamlit yerine), gerisi aynı
```

### API

| Uç | İş |
|---|---|
| `GET /api/health` | sağlık |
| `GET /api/templates` | şablonların parametre tanımları (ad, etiket, birim, min, max, varsayılan) ve açıklama metni |
| `POST /api/material/load` | dosya yükler; sütunlar ve tahmin döner |
| `POST /api/material/sample` | örnek veriyi yükler |
| `POST /api/material` | test yolu (`file_id`, `mode`, sütunlar, A0, L0, ν) veya CSV yolu (`file_id`, E, ν) → malzeme özeti (E, akma, kaynak, test eğrisi); hata Türkçe ve alan adlı |
| `POST /api/cases` | parametreler + tarama → durum sayısı, ya da geçersizlik nedeni |
| `POST /api/run` | işi başlatır. Çalışan iş varsa 409 "Zaten bir çözüm sürüyor." |
| `GET /api/run` | işin durumu: boşta / başlatılıyor / çözülüyor / bitti / hata; i/n, o ana kadarki sonuç satırları, klasör, hata mesajı |
| `POST /api/run/stop` | durdurma isteği |
| `GET /api/run/csv` | `results.csv` dosyası |
| `GET`/`PUT /api/settings` | tema |

- Hata biçimi MaterialFit'inkiyle aynı: `{"error": {"message", "field"}}`.
- İlerleme **yoklamayla** alınır: arayüz `GET /api/run`'u 500 ms'de bir sorar. SSE yerine
  yoklama seçildi çünkü daha basit ve test etmesi kolay.

### İş ve durdurma

- `jobs.py` tek bir `threading.Thread` içinde `runner.run_study` çağırır.
- **Çekirdeğe izin verilen tek değişiklik:** `run_study`'ye isteğe bağlı bir
  `on_update(results, folder)` geri çağrısı eklenir.
  - Klasör açılınca ve her durum yazılınca çağrılır.
  - İş, canlı satırları ve klasörü buradan alır; satırlar `CaseResult` nesneleri olarak gelir,
    eğriler dahil.
  - Varsayılanı hiçbir şey yapmaz. Mevcut çağrılar ve testler etkilenmez.
- **Durdurma:**
  - Durdurma bayrağı kalkmışsa `on_update` bir `StopRequested` hatası fırlatır.
  - `run_study` bunu zaten bir kesinti gibi işler: kalan durumları işaretler, klasöre yazar,
    ANSYS'i kapatır.
  - Durdurma ancak durumlar arasında etkili olur. ANSYS açılırken veya bir durum çözülürken
    basılırsa, o adım bitince uygulanır.
  - Ekranda "Durduruluyor… (bu durum bitince)" yazar. Tek durumluk çekmede bu dakikalar
    sürebilir; bu kabul edildi.
- **İşin durumları:**
  - boşta
  - ANSYS açılıyor
  - çözülüyor
  - bitti
  - durduruldu: satırlar ve CSV mevcut
  - hata
- **Üst şerit yalnızca işin durumunu gösterir.** Lisansı ya da VPN'i ayrıca denemez, çünkü
  ANSYS'i açmak ~13 saniye sürüyor ve lisans tüketiyor. Bu yüzden şeritte "hazır" diye bir
  durum yok: boşta durumda "Boşta · çözümde İTÜ VPN gerekir" yazar.
- **"Model nasıl kuruldu?" metni:** `explanation_md` küçük bir Markdown metni. Kalın yazı,
  liste ve paragraf için arayüzde küçük bir dönüştürücü yazılır; vitest ile test edilir.
  Yeni bir bağımlılık eklenmez.
- `MapdlUnavailable` → iş "hata" durumuna geçer, Türkçe VPN mesajıyla.
- Malzeme sunucu belleğinde tutulur (`file_id` → yüklenen tablo), MaterialFit `store.py` gibi.
  Çekme şablonu çağrı sırasında malzemeden kurulur.

### Pencere kapanışı

- Launcher, Streamlit yerine `uvicorn server.main:app` başlatır.
- Kapanış temizliği aynı kalır: sunucu ağacı `taskkill /T /F`, sonra `kill_recorded(pid_file)`.
- ANSYS, sunucu sürecinin alt süreci olur.

## Testler

- **pytest (sunucu):** sahte `mapdl_factory` ile her uç. İçerir:
  - iş akışı (başlat → ilerleme → bitti),
  - durdurma,
  - 409,
  - VPN hatası,
  - malzeme hataları.
- **pytest (çekirdek):** mevcut testler aynen kalır. `test_app.py` (AppTest) silinir.
- **vitest:** `fmt`, tarama durum sayısı, store mantığı.
- **Playwright e2e (Edge):** sunucu sahte ANSYS ile çalışır.
  - `SIMLINK_FAKE_MAPDL=1` ortam değişkeni sunucuda iki şeyi değiştirir:
    - şablonların `solve` adımı, el formülüne yakın sayılar üreten sahte bir çözümle değiştirilir;
    - `mapdl_factory` sahte bir nesne döndürür.
  - Bu yalnız test içindir ve `server/` içinde kalır. Şablon kodu buna hiç dokunmaz.
  - Akış 1: plaka taraması çöz, tablo ve grafik görünür.
  - Akış 2: çekmede örnek veriyle çöz.
- **Gerçek ANSYS (VPN):** `SIMLINK_MAPDL=1 pytest -m mapdl` aynen. Ayrıca yeni arayüzden bir
  plaka taraması ve bir çekme çözümü elle denenir; ekran görüntüsü kullanıcıya gönderilir.

## Kısıtlar

- Python 3.14 venv. Bağımlılıklar:
  - eklenen: `fastapi`, `uvicorn`, `python-multipart`
  - çıkarılan: `streamlit`
  - `psutil` kalır.
- Node v26 var. Kısayol için Node gerekmez, çünkü `web/dist` repoda tutulur.
- Sürümler MaterialFit `package.json` ile aynı (Svelte 5, Vite 8, Plotly basic-dist-min).
- Bütün metinler Türkçe.
- GitHub'a gönderme yok; kullanıcı ayrıca isteyene kadar.

## Uygulayıcıya bırakılanlar (benim kararlarım)

- Bileşenlerin nasıl bölüneceği; MaterialFit'ten hangilerinin kopyalanıp uyarlanacağı:
  `TopStrip`, `ThemeToggle`, `Field`, `NumberBox`, `Icon`, `DropZone`, chart theme, `tokens.css`,
  `base.css`.
- Yoklama aralığı ve ilerleme çubuğunun görünümü.
- README, elle analiz rehberi ekran görüntüleri ve masaüstü kısayolu buna göre güncellenir.
