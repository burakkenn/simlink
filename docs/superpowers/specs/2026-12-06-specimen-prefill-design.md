# Numune bilgisi → şablonlar otomatik dolsun — kısa tasarım

**Neden (kullanıcı, 2026-12-06):** "Tüm şablonlar ayarlanabilir olsun; veri girdiğimizde verideki bilgileri
SimLink kendisi doldursun, doldurulamayanlara sonra bakarız." Bugün test A₀/L₀ malzeme kartına elle
giriliyor ama çekme şablonunun D/L0 kutularına geçmiyor — aynı bilgi iki kez giriliyor, biri yanlışsa
karşılaştırma sessizce bozuluyor. Çentikli numune şablonundan **önce** yapılacak (kullanıcı kararı).

## Kullanıcının seçtiği yol: 1 + 3
- (1) Malzeme kartında girilen bilgiler şablona aktarılır; (3) bu bilgiler bir "Numune bilgisi"
  bölümünde toplanır. (2) dosya başlığından okuma — ertelendi, öyle bir dosya gelince.

## Davranış
- Malzeme kartı, "Çekme testi dosyası" kaynağında, iki veri türünde de "Numune bilgisi" gösterir:
  şekil **Yuvarlak** (çap D; A₀ hesaplanıp gösterilir) / **Yassı** (genişlik × kalınlık), ölçü boyu L₀,
  isteğe bağlı Lc, R, Dg. A₀ kutusu kalkar (D ya da genişlik×kalınlıktan hesaplanır).
- Örnek veri: Yuvarlak, D = 10 mm (A₀ = 78.5 mm²), L₀ = 50 mm.
- Malzeme hazır olunca şablon kutuları dolar, her kutunun yanında etiket:
  - **testten** — değer numune bilgisinden / malzemeden geldi;
  - **varsayılan — testte yok** (sarı) — şablonun numune ölçüsü ama numune bilgisinde yok;
  - **varsayılan — test yassı** (sarı) — yuvarlak şablona yassı numunenin çapı aktarılamaz;
  - **elle** — kullanıcı kutuyu değiştirdi; SimLink artık üstüne yazmaz.
- Çekme şablonu: D, L0, Lc, R, Dg numune bilgisinden. `defect` model ayarıdır, etiketi yok.
- Delikli plaka: E ve ν malzemeden ("testten"); plaka geometrisi testle ilgisiz, etiketsiz.
- Workbench CSV kaynağı: numune bilgisi yok; yalnız E ve ν aktarılır.
- Her kutunun nereden geldiği çalışma klasöründeki `inputs.json`'a `param_sources` olarak yazılır.

## Yaklaşımlar
1. **Eşleme arka uçta (seçilen):** `simlink/specimen.py` hangi bilginin hangi şablon kutusuna gittiğini
   ve eksikleri hesaplar; API malzeme cevabında `fills` / `missing` döner; ön uç sadece uygular ve
   "elle" olanları korur. Python testleriyle sınanır, yeni şablon (çentikli) kendi eşlemesini ekler.
2. Eşleme ön uçta — her şablon için TypeScript'te tekrar; şablon bilgisi Python'da olduğundan çift kayıt.
3. Numune bilgisini şablonun kendisi okusun (sunucu tarafında parametre ezme) — kullanıcının "elle"
   değiştirmesini ezer ya da karmaşık durum tutar.

## Hedef dışı
- Dosya başlığından ölçü okuma; yassı numune şablonu; birim dönüştürme.
