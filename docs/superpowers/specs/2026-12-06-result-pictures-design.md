# Sonuç görüntüleri (renk haritaları) — kısa tasarım

**Neden:** Kullanıcı çözümden sonra "malzeme nerede yükleniyor" sorusunu SimLink içinde görmek
ve staj/CV için hazır, ANSYS benzeri renkli resimler istiyor (ChatGPT öneri videosundaki 6. madde;
kullanıcı sıralamada 1. sıraya koydu, 2026-12-06).

## Hedefler
- Her "tamam" durum için, sık ağ (mesh_level=1) çözümünden PNG renk haritaları, çalışma klasörüne
  `case_NNN_<tür>.png` olarak kaydedilir. **Taramada her durum** (kullanıcı kararı: "hepsi olsun").
- Delikli plaka: `vonmises` (von Mises, MPa), `deform` (toplam yer değiştirme, mm; şekil büyütülmüş).
  Çeyrek model iki eksende aynalanıp **tam plaka** gösterilir.
- Çekme numunesi: `vonmises`, `plastic` (eşdeğer plastik şekil değiştirme), `deform`.
  Eksenel simetrik yarım kesit, y=0'da aynalanıp eksen etrafında döndürülerek **3B numune** gösterilir
  (kullanıcı kararı). Gösterilen an: eğrinin bittiği an (kuvvet tepeden düştükten sonraki
  son kayıtlı alt adım), yani boyun verme görünür.
- Arayüzde "Görüntüler" kartı: durum seçici, tür sekmeleri, tıklanınca büyüyen resim.

## Hedef dışı
- Döndürülebilir/etkileşimli 3B görüntüleyici (kullanıcı reddetti).
- Ağ (mesh) resmi, "yakınsamadı"/"hata"/"geçersiz" durumların resmi.

## Yaklaşımlar
1. **PyVista ile kendi çizimimiz (seçilen).** Ağ ve düğüm değerleri PyMAPDL'den alınır, PyVista
   ekran dışı çizer. Aynalama ve döndürme bizim elimizde; ANSYS'e benzer 9 bantlı renk skalası.
   Denendi: gerçek ANSYS ile arka plan iş parçacığında çalışıyor, resim başına ~1 sn.
2. MAPDL'in kendi `/SHOW,PNG` çıktısı — klasik, eski görünüm; aynalama/3B için ayrı komutlar,
   çıktı denetimi zor.
3. Etkileşimli 3B (vtk.js) — kullanıcı istemedi, büyük iş.

## Kararlar (benim çağrılarım, kullanıcı düzeltebilir)
- Kart sağ dar sütunda değil, **sol geniş sütunda grafiğin altında** — resimler 300 px'e sığmaz.
- Resim üretimi hata verirse durum yine "tamam" kalır, sadece resmi olmaz (sonuçlar asla resim
  yüzünden kaybolmaz).
- Sahte ANSYS modunda (testler) gerçek çizim kodu sentetik bir ağla çalışır, böylece arayüz testi
  resim görür.
- `pyvista` requirements.txt'e eklenir (zaten kurulu).
