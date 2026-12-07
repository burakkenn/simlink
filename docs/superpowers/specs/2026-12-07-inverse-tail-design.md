# Boyun sonrası eğriyi testten bul (ters çözüm) — tasarım

**Tarih:** 2026-12-07 · **Önizleme (onaylı):** `2026-12-07-inverse-tail-preview.png`

## Amaç
Çekme testinde boyun verdikten sonra gerçek gerilme–gerinim eğrisi testten doğrudan hesaplanamaz;
MaterialFit bu kısmı tahminle uzatıyor. SimLink, eğrinin bu kısmını ANSYS'te numuneyi tekrar tekrar
çekip kuvvet–uzama eğrisini teste oturtarak bulacak (ters sonlu eleman çözümü). Hedef: genel
kullanışlı bir özellik (kullanıcı projeyi kendi gelişimi için yapıyor).

## Hedefler / hedef dışı
- Hedef: Çekme numunesi sekmesinde yeni kart; yüklü test eğrisini (MaterialFit'ten okunan) hedef alır;
  bulunan eğri "Bu eğriyi kullan" ile Çekme ve Çentikli sekmelerinin malzemesi olur; CSV indirilebilir.
- Hedef dışı: kopmanın modellenmesi; parça parça (B) uydurma; Bridgman (C); MaterialFit'i değiştirmek;
  çentikli testlerle uydurma (ileride).
- Anti-hedef: kullanıcıya teste oturmamış bir eğriyi "oturdu" diye göstermek.

## Yaklaşımlar
- **A — formülle uzatma (seçildi):** boyun sonrası tek parametreli Ling (1996) eğrisi, ANSYS ile 1 boyutlu arama.
  Hızlı (≈10–20 çözüm), pürüzsüz eğri, başka şablonlarda güvenle kullanılır.
- B — parça parça uydurma: teste birebir oturur ama 100+ çözüm ve dalgalı eğri riski.
- C — Bridgman: boyun çapı ölçüsü gerekir, verimizde yok.

## Kararlar
- **Eğri (Ling):** gerçek gerinim ε ≥ ε_u için σ(ε) = σ_u · [ w·(1 + ε − ε_u) + (1 − w)·(ε/ε_u)^ε_u ].
  ε_u, σ_u: test eğrisinin UTS noktasının gerçek değerleri (ε_u = ln(1+e_u), σ_u = s_u(1+e_u)).
  Her iki terim ε_u'da değer σ_u ve eğim σ_u verir (Considère sağlanır). Ayar düğmesi w ∈ [0, 1].
- **Tablo:** ε_u'dan önceki kısım MaterialFit tablosundan aynen; ε_u'da (εp_u, σ_u) noktası; sonrası
  25 nokta, plastik gerinim εp_u'dan 1.5'e kadar (εp = ε − σ/E), kesin artan.
- **Hedef aralık:** test eğrisinde UTS'den son noktaya kadar; ardışık iki nokta arasında UTS'nin %5'inden
  büyük ilk düşüş kopma sayılır ve aralık ondan önce biter.
- **Hata ölçüsü:** bu aralıktaki test noktalarında |F_sim − F_test| / F_test ortalaması (%).
  Simülasyon aralığın sonuna (%95'ine) ulaşamazsa o deneme 1e9 sayılır.
- **Arama:** sınırlı skaler arama (scipy `minimize_scalar`, bounded, xatol 0.01), en çok 40 çözüm.
  Bulunan w sınıra (≤0.02 veya ≥0.98) dayanırsa uyarı: "formül bu teste yetmeyebilir".
- **"Oturdu" sayılma:** ortalama fark ≤ %2 → "✔ oturdu"; değilse "! oturmadı — en iyi: %X".
- **Ağ ve ölçüler:** son Çekme çözümünün parametreleri ve seçilen ağ adımı kullanılır; bu yüzden kart
  ancak testli bir Çekme çözümü "Bitti" olduktan sonra aktif.
- **Çözüm uzunluğu:** ters çözüm modunda numune, ölçü boyu uzaması hedef aralığın sonunu %5 geçene kadar
  çekilir; eğri %98 düşüşte kesilmez, hedef uzamada kesilir.
- **Bir ANSYS işi:** ters çözüm ve normal çözüm aynı anda çalışmaz (biri sürerken diğeri 409).
- **Kullan:** sunucudaki malzeme bulunan tabloyla değişir (test eğrisi aynı kalır), kaynak
  "… + ters çözüm (w=0.62)". Malzeme kartında bir şey değiştirilirse malzeme yeniden kurulur ve ters
  çözüm etkisi kalkar (bilinçli).
- **Kayıt:** `ters_cozum/` klasörüne `denemeler.csv` (w, fark %) ve `egri.csv` (MaterialFit tablo başlıkları).
- **Sahte mod (testler):** sahte çekme çözümü, boyun sonrası kuvveti tablonun εp=εp_u+0.3'teki gerilmesinin
  w=0.6 Ling değerine oranıyla ölçekler; arama 0.6 civarında oturur.

## Kullanıcıya görünen metinler (önizlemedeki gibi)
Kart başlığı "Boyun sonrası eğriyi testten bul (ters çözüm)"; tuş "▷ Boyun sonrası eğriyi testten bul"; çalışırken "Deneme N / en çok 40 ·
testle şu anki fark %X" + Durdur; bitince iki grafik (malzeme eğrisi: testten biliniyor / eski tahmin /
bulunan; kuvvet–uzama: test / eski / bulunan), özet cümlesi, "Bu eğriyi kullan", "Eğriyi indir (CSV)".

## Kurucuya kalanlar
Grafik renk/çizgi ayrıntıları mevcut ChartPanel stiline uyar; ilerleme yoklaması mevcut 500 ms düzeni.

## Sonradan eklenenler (2026-12-07)

- Düğme ayarı Ling karışımı değil: MaterialFit'in kendi kuyruğu eğiliyor,
  `tail(εp) = old(εp)·σu/old(εpu)·(1 + a(εp−εpu))`, a = −0.6 (k=0) … 0.9 (k=1); k = 0.4 eski kuyruğu aynen bırakır.
- Gerçek test verisiyle doğrulanamadı: bakılan açık veriler (BAM S355 yassı numune, ekstensometre %3.9'da sökülmüş;
  Mendeley Q235 yuvarlak ama ekstensometre sütunları boş) boyun sonrası uzamayı vermiyor.
- İkiz sınav (gerçek ANSYS, ağ seviyesi 1): ANSYS'in kendi ürettiği "test" eğrisinden bilinen kuyruk
  bulundu — k 0.55 → 0.556, k 0.28 → 0.297; kuyruk farkı %0.07–0.08, 9'ar deneme, ~7 dk.
  Çok sert (0.75: boyun hiç oluşmadı) ve çok yumuşak (0.15: çözüm yakınsamadı) gizli cevaplar sınanamadı.
- Kartta her sonucun altında not: "Not: Bu özellik henüz gerçek bir çekme testiyle doğrulanmadı. Kullanmadan önce
  grafiklere bakıp sonucu kendin kontrol et." Gerçek testle doğrulanınca kaldırılacak.
