# SimLink — tasarım (v1)

## Amaç ve neden
SimLink, ANSYS'te elle tıklayarak yapılan yapısal analizleri Python'dan tanımlayıp tekrar tekrar çalıştıran, sonuçları kendisi kontrol eden ve tablo/grafik olarak toplayan bir PC aracı.

Kullanıcı: İTÜ Metalurji-Malzeme 3. sınıf öğrencisi, kodlama bilmiyor, ANSYS'i henüz çok az elle kullandı. Neden istiyor (2026-12-03):
- **Staj / CV:** "Python ile ANSYS otomasyonu" + kendi yaptığı ve mülakatta anlatabileceği 1–2 bitmiş çalışma (delikli plaka, çekme numunesi).
- **MaterialFit'i tamamlamak:** MaterialFit'in UTS sonrası tahminini ileride ANSYS ile tersine çözerek ölçüme bağlamak (v2).
- **Bitirme projesi:** ANSYS ile yapısal/mekanik davranış; parametre çalışmaları.

Başarı: Kullanıcı aracı açar, şablon seçer, bir boyutu aralık olarak verir, "Çöz"e basar; araç her durumu MAPDL'de çözer, sonucu kitap/analitik değerle karşılaştırır, ağ yeterliliğini kontrol eder, tablo + grafik + çalışma klasörü üretir. Kullanıcı her şablonun neyi nasıl modellediğini uygulama içindeki Türkçe açıklamadan okuyup kendi cümleleriyle anlatabilir.

## Hedefler (v1)
1. **İki şablon:**
   - **Delikli plaka:** sonlu genişlikte plaka, ortada dairesel delik, tek eksenli çekme, doğrusal elastik. Çıktılar: en büyük σ (deliğin kenarında), net kesite göre Kt, kitap formülüyle (Heywood/Howland tipi Kt(d/W) bağıntısı, Peterson'da verilen) fark %.
   - **Çekme numunesi:** yuvarlak çekme numunesi (ölçüler ASTM E8 yuvarlak standart numune varsayılanı, arayüzde değiştirilebilir), deplasman kontrollü, doğrusal olmayan statik (büyük şekil değiştirme açık). Malzeme iki yoldan gelir: (a) ham deney dosyası → MaterialFit'in `analyze` fonksiyonu (E, MISO tablosu, mühendislik eğrisi aynı hesapla), ν kullanıcıdan; (b) MaterialFit'in Workbench CSV'si + elle E ve ν. Çözüm UTS'yi biraz geçince durur (kuvvet en yüksek değerinden %2 düşünce). Çıktılar: sanal ekstansometreyle (ölçü boyu L₀) kuvvet–uzama ve bundan mühendislik gerilme–gerinim eğrisi; deney verisi varsa **mühendislik gerilme–gerinim** olarak UTS'ye kadar karşılaştırma (numune şeklinden bağımsız, böylece yassı numune verisiyle de karşılaştırılabilir). v1'de bu şablonda tarama yok: tek çözüm + doğrulama; ağ kontrolünün ana çıktısı en büyük kuvvet.
2. **Parametre taraması:** 1 ya da 2 parametre, her biri aralık + adım sayısı (ızgara). Her durum ayrı çözülür; biri başarısız olursa diğerleri devam eder, başarısız olan tabloda işaretlenir.
3. **Kendini kontrol:**
   - Her şablonun bilinen bir referansı var (plaka: Kt formülü; numune: elastik bölgede F = E·A₀·ΔL/L₀ ve MaterialFit eğrisi). Fark eşiği aşarsa uyarı.
   - Otomatik ağ kontrolü: aynı durum bir kademe ince ağla tekrar çözülür; ana çıktı > %2 değişirse "ağ yetersiz" uyarısı.
4. **Arayüz:** MaterialFit gibi kendi penceresinde açılan Streamlit uygulaması (pythonw başlatıcı + Edge uygulama modu, masaüstü kısayolu). Türkçe.
5. **Lisans/VPN:** Çözmeden önce MAPDL'i başlatmayı dener; lisans alınamazsa "İTÜ VPN'i açık mı?" diye Türkçe, anlaşılır hata verir. Çözüm sırasında ilerleme gösterilir (durum 3/10).
6. **Çalışma kaydı:** Her çalıştırma bir klasöre yazılır (girdiler JSON, sonuç CSV, grafikler PNG, MAPDL log'u). Aynı girdilerle tekrar çalıştırılabilir.
7. **Şablon açıklamaları:** Her şablonda "Model nasıl kuruldu" bölümü: geometri, simetri, eleman tipi, sınır koşulları, yük, ağ, referans formül — mülakatta anlatılacak düzeyde, sade Türkçe.
8. **Elle analiz rehberi:** `docs/elle-analiz-rehberi.md` — kullanıcının delikli plakayı Workbench Mechanical'da elle çözmesi için adım adım rehber + Design Points ile tarama denemesi. Elle sonuç SimLink sonucuyla karşılaştırılır (aynı çözücü, aynı problem).

## Hedef dışı (v1)
CAD dosyası açma; Workbench/Mechanical'ı otomatikleştirme (PyMechanical); modal, ısıl, temas, burkulma; optiSLang; uzak/küme çözüm; MaterialFit ile tersine çözme (v2 — ama çekme numunesi şablonu buna uygun kurulur: malzeme tablosu girdi, kuvvet–uzama çıktı, tek fonksiyon çağrısıyla).

## Kaçınılacaklar (çalışsa bile başarısızlık sayılır)
- Kontrolsüz sonuç: referans karşılaştırması ve ağ kontrolü yapılmamış bir sonuç "doğru" gibi gösterilmez.
- Kara kutu: kullanıcının açıklayamayacağı model. Her şablonun açıklaması zorunlu.
- Sessiz birim hatası: tüm hesaplar N, mm, MPa; arayüzde birimler hep yazılı.

## Kısıtlar
- ANSYS 2026 R1 (v261), `C:\Program Files\ANSYS Inc\v261\ANSYS\bin\winx64\ANSYS261.exe`; lisans İTÜ sunucusundan, **VPN açıkken**. Python'dan (gRPC) lisans alınıp alınamadığı henüz denenmedi — planın ilk işi bu.
- Python 3.14 (sistemde tek sürüm), PyMAPDL `ansys-mapdl-core` 0.74.x (Python 3.14 destekli), VTK 9.7 (cp314 wheel var).
- Windows 11, tek kullanıcı, yerel. Proje: `C:\claude_code\simlink`, ayrı git deposu; sonra gizli GitHub deposu `burakkenn/simlink` (noreply e-posta).
- MaterialFit bağlantısı: MaterialFit paketi SimLink ortamına salt okunur bağımlılık olarak kurulur (`pip install -e ../materialfit`); SimLink onun `load_table`, `to_engineering`, `analyze` fonksiyonlarını çağırır, MaterialFit'in koduna dokunmaz. Workbench CSV'si (`Plastic Strain [-],Stress [MPa]`) E ve ν içermediği için CSV yolunda bunlar elle girilir.
- Testler: ANSYS gerektirmeyen kısımlar (referans formüller, ızgara, sonuç işleme, CSV okuma) her zaman çalışan birim testleriyle; MAPDL gerektirenler ayrı işaretli entegrasyon testleri (VPN açıkken elle çalıştırılır).

## Yaklaşımlar
- **A (seçildi) — Python → MAPDL (PyMAPDL), geometri koddan.** En olgun, hızlı, lisans açısından en sade; yüzlerce tekrarlı çözüm (v2 tersine çözme) için uygun; MaterialFit ile aynı yapı. Kullanıcı elle Workbench'te çalışacak, araç MAPDL çekirdeğini kullanacak; çözücü aynı olduğundan iki sonucun karşılaştırılması doğrulama olarak kullanılır.
- **B — Python → Workbench Mechanical (PyMechanical).** Elle kullanılan ortamla aynı ama ağır, yavaş, kırılgan, geometri için ayrıca SpaceClaim/Discovery otomasyonu gerekir. Reddedildi.
- **C — Kod yok, Workbench Design Points.** Basit taramalar için yeterli ve hazır; ama otomatik doğrulama, MaterialFit bağlantısı/tersine çözme ve CV değeri yok. Araç olarak reddedildi; kullanıcı elle analiz rehberinde bir kez deneyecek.
Kullanıcı A'yı seçti (2026-12-03): kendini kontrol, tersine çözme ve CV gerekçeleriyle.

## Kullanıcının kararları
- Genel otomasyon aracı, şablon mantığıyla; v1 şablonları delikli plaka + çekme numunesi.
- Kodu Claude yazar; kullanıcı önce delikli plakayı elle (rehberle) çözer, sonra aynı problemi SimLink'le karşılaştırır, sonra çalışmayı kendisi yapar.
- Yaklaşım A.

## Claude'un kararları (düzeltilebilir)
- Arayüz Streamlit + MaterialFit tarzı başlatıcı (kullanıcı kod yazmayacak).
- Delikli plaka 2B düzlem gerilme + çeyrek simetri; çekme numunesi 2B eksenel simetrik (boyun verme için ölçü boyu ortasında çok küçük çap kusuru). Daha hızlı, ağ kontrolü ucuz, anlatması kolay.
- Ağ eşiği %2, referans fark eşiği plaka için %3, numune elastik kısım için %2.
- Lisans testi (planın ilk işi) başarısız olursa geliştirme durur ve kullanıcıyla birlikte yeniden bakılır (ör. MAPDL'i toplu modda `ANSYS261.exe -b` ile APDL girdi dosyası üzerinden çalıştırmak). Yedek yol önceden kurulmaz.
- Çekme numunesinde boyun verme ve sonrası (deney eğrisini UTS ötesinde yakalamak) v2'nin işi; v1'deki küçük çap kusuru sadece boyunun ölçü boyu ortasında başlamasını sağlar.
- v2 (tersine çözme) için numune şekli önemli: kullanıcının lab numunesi yassı çıkarsa v2'de 3B/yassı numune şablonu eklenir. v1 yuvarlak.
- Çalışma klasörü: `%USERPROFILE%\Documents\SimLink\runs\<tarih-saat>_<şablon>`.

## Kurucuya kalanlar
Eleman tipleri, ağ boyutlandırma ve inceltme kademeleri, çekme numunesinin tam ölçüleri (ASTM E8 yuvarlak standardından), Kt formülünün tam hâli ve kaynağı, MAPDL oturumunun durumlar arasında yeniden kullanımı, ilerleme gösterimi, hata mesajlarının metni.
