# MaterialFit — Tasarım Belgesi (2026-12-01)

## Amaç ve neden
Çekme deneyi verisinden malzeme parametrelerini çıkaran, sonucu ANSYS'e girilecek formatta veren bir PC aracı.
- **Neden:** Metalurji-malzeme altyapısını CAE/ANSYS kariyer hedefine bağlayan, gerçekten kullanılan ve doğrulanabilen bir portfolyo projesi (GitHub + demo). Lab raporlarında ve ANSYS'te plastik analiz kurarken de iş görür.
- İleride SimLink (Python → ANSYS otomasyonu) aynı hesap modülünü kullanacak.

## Hedefler
1. Çekme verisini yükle (CSV/Excel).
2. Hesapla: E (elastik bölge eğimi), akma dayanımı (%0.2 offset), çekme dayanımı (UTS), uniform uzama, kopma uzaması.
3. Mühendislik → gerçek gerilme-gerinim (boyun verme başlangıcına, yani UTS'ye kadar).
4. Hollomon (σ = K·εⁿ) ve Ludwik (σ = σ₀ + K·εⁿ) uydurma; R² ile uyum kalitesi.
5. Grafikler: mühendislik eğrisi + %0.2 offset doğrusu, gerçek eğri + model eğrileri.
6. ANSYS çıktısı: Workbench Engineering Data "Multilinear Isotropic Hardening" tablosu (plastik gerinim – gerçek gerilme, CSV) + E ve ν değerleri.
7. Tek tıkla açılış (masaüstü kısayolu).

## Hedef olmayanlar (şimdilik)
- Mobil uygulama, internete açık servis.
- Johnson-Cook (yüksek gerinim hızı / sıcaklık deneyi ister, elimizde yok).
- Yorulma, kırılma.
- Modal test projesiyle birleştirme (kullanıcı kararı).
- ANSYS'i doğrudan çalıştırmak (bu SimLink'in işi).

## Başarısızlık sayılacak durumlar
- Sonuçları sessizce yanlış hesaplaması — örn. kötü veride uyarı vermeden saçma bir E bulması. Belirsiz durumda **uyarı** göstermeli.
- Kodlama bilmeyen kullanıcının açamaması / kullanamaması.

## Kısıtlar
- Kullanıcı kod yazmıyor → arayüz Türkçe, sade; kurulum ve açılış Claude'da.
- Şu an lab ham verisi yok → araç veri kaynağından bağımsız; testler sentetik veriyle (E, akma, n bilinen yapay eğri), sonra açık veri setleriyle.
- ANSYS: tam İTÜ akademik lisansı, VPN gerekli — bu araç ANSYS'e bağlanmadığı için etkilenmez.
- Birimler: MPa, mm, gerinim boyutsuz.

## Yaklaşımlar
| | Yaklaşım | Artı | Eksi |
|---|---|---|---|
| **A (seçildi)** | Streamlit — PC'de çalışan, tarayıcıda açılan uygulama | Uygulama görünümü, kolay demo, hızlı geliştirme | Başlatma komutu gerekir → kısayolla çözüldü |
| B | Jupyter defteri | En hızlı | Uygulama değil, kodlamayan için zahmetli |
| C | PySide/Qt masaüstü penceresi | Klasik program hissi | Aynı işi çok daha uzun sürede yapar |

Kullanıcı A'yı seçti; kısayolu Claude kuracak.

## Claude'un verdiği kararlar (itiraz edilebilir)
- **Girdi iki türlü:** (a) doğrudan gerilme–gerinim sütunları, (b) kuvvet (N) – uzama (mm) + numune kesit alanı A₀ ve ölçü boyu L₀ (kullanıcı girer). Sütun seçimi arayüzden yapılır.
- **E bulma:** eğrinin başındaki en doğrusal bölgeye otomatik doğru uydurma; kullanıcı aralığı kaydırıcıyla elle değiştirebilir (makine esnekliği yüzünden ham verilerde E sık sık düşük çıkar — bu durumda uyarı).
- **Akma noktası belirgin malzemeler (Lüders platosu, düşük karbonlu çelik):** üst/alt akma raporlanır, Hollomon uydurmada plato dışlanır.
- **ν (Poisson oranı):** çekme deneyinden çıkmaz; kullanıcı girer, varsayılan 0.3.
- **ANSYS formatı:** Workbench Engineering Data (yeni başlayan biri Workbench kullanır). APDL `TB,MISO` komut çıktısı opsiyonel ek olarak verilebilir.
- **Kod yapısı:** hesaplar ayrı Python modülü (`materialfit/core`), arayüz ayrı (`app.py`) — SimLink ileride çekirdeği doğrudan çağırır.
- **Testler:** sentetik eğrilerle otomatik testler (bilinen E/akma/n geri bulunuyor mu).
- **Konum:** `C:\claude_code\materialfit\`, git deposu olarak; GitHub'a gönderme kullanıcı isteyince.

## Arayüz düzeni (kullanıcı seçti: B)
Tek sütun, yukarıdan aşağı 4 adım (taslak: `docs/mockups/duzen-secenekleri.png`):
1. **Veriyi yükle** — dosya, veri türü (gerilme–gerinim / kuvvet–uzama), sütun seçimi, A₀, L₀, ν.
2. **Elastik bölgeyi kontrol et** — eğri + E doğrusu + %0.2 offset; aralık kaydırıcısı; E değeri ve gerekirse uyarı.
3. **Sonuçlar ve modeller** — E, Rp0.2, UTS, uzamalar; gerçek eğri + Hollomon/Ludwik, R².
4. **ANSYS'e aktar** — CSV indir.
Arayüz dili Türkçe.

## Builder'a bırakılanlar
Kütüphane seçimleri (pandas, numpy, scipy, plotly), dosya yapısının ayrıntısı, arayüz yerleşimi, uyarı eşikleri.
