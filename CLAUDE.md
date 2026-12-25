# SimLink: proje kuralları

SimLink, çekme testi dosyasını malzeme verisine çevirir (1 · Malzeme), sonra hazır numuneleri ya da kullanıcının STEP
parçasını ANSYS'te çözer (2 · Simülasyon). Windows masaüstü uygulamasıdır. Ne yaptığı, klasörler ve komutlar `README.tr.md`
içinde; burada yalnızca kararlar ve kurallar var. Bir üst klasördeki `CLAUDE.md` de geçerlidir.

## Değişmeyen ilkeler
- **Sessizce yanlış sayı yok.** Sonuç güvenilmezse (ağ oturmadı, keskin köşe, sabit kenar, eksik veri) uygulama bunu
  kendisi söyler. Tahmin, "tahmin" diye yazılır.
- **Ekrandaki sonuç ANSYS'ten gelir.** Temsilî renk ya da sayı yalnızca önizlemede olur.
- **Kullanıcı basmadan bir şey değişmez.** Yardımcı (yapay zekâ) yalnızca önerir, sonucu kendi yazmaz; sayıyı sayfa koyar.
  STEP dosyası, dosya adları ve test verisi yapay zekâya gönderilmez.
- **ANSYS bilmeyen biri kullanabilmeli.** Kısa cümle, günlük kelime.

## Hesap
- Ağ, ana sonuç %2'den az değişene kadar sıklaştırılır: kendiliğinden en çok 4 ağ, düğmeyle 6'ya kadar. Bu sınırları
  kullanıcıya sormadan değiştirme.
- Kendi parçada yalnızca köşe düğümlerinin gerilmesi okunur; ANSYS kenar ortası düğümlerde 0 döndürür.
- Malzemenin tek kaynağı Malzeme adımıdır. Test yüklüyse numune kutuları testten dolar; yeni şablon da
  `simlink/specimen.py` içindeki `prefill()` işlevine eklenir.
- Ters çözüm ilk eğriden daha kötü bir eğri önermez. Yuvarlak numunedeki "henüz gerçek bir çekme testiyle doğrulanmadı"
  notu, gerçek testle doğrulanana kadar kalır.
- Hesap değiştiyse bilinen bir çözümle ya da gerçek testle karşılaştır. Kabul sınırını çözmeden **önce** yaz; tutmayan
  sonucu da `validation/` içinde bırak.

## Arayüz
- Ekranda tek yıldız var: Simülasyon'da havada duran 3D numune ya da parça, Malzeme'de eğri. Diğer özellikler sağda birer
  satırdır, basınca yerinde açılır. Form ve kart yığını yapma.
- Renkler ve yazı tipi `web/src/styles/tokens.css` içinden gelir. Açık ve koyu tema birlikte çalışmalı.
- Ayrı telefon tasarımı yok. "Hareketi azalt" açıksa hiçbir şey sallanmaz.
- Kullanılamayan araç yerinde soluk durur ve nedenini yazar.
- Her metin Türkçe yazılır, İngilizcesi `i18n/en.json` dosyasına eklenir.

## Çalışma düzeni
- ANSYS okulun lisansıyla, VPN üzerinden çalışır. Önce çözmeyi dene; VPN'i açmasını ancak bağlantı hatası çıkarsa iste.
- ANSYS'siz deneme: `SIMLINK_FAKE_MAPDL=1`. Yanında **mutlaka** `SIMLINK_OUT_ROOT` ile geçici klasör ver, yoksa sahte
  sonuçlar kullanıcının gerçek çalışmalarına karışır.
- Bitti demeden önce `.venv\Scripts\pytest -q` ve `npm --prefix web test`. Arayüz değiştiyse ayrıca
  `npm --prefix web run build` ve `npm --prefix web run e2e`; `web/dist/` de commit'e girer.
- ANSYS modeli değiştiyse gerçek ANSYS testleri: `SIMLINK_MAPDL=1` ile `.venv\Scripts\pytest -m mapdl`.
- README yalnızca bugünkü hâli anlatır: geçmiş yok, "MaterialFit" kelimesi yok. `README.md` ve `README.tr.md` aynı
  commit'te değişir.
- Depo herkese açıktır: şifre, anahtar, lisans sunucusu adresi ve kişisel bilgi girmez.

## Denendi ya da istenmedi, yeniden önerme
- **Çentiğe göre değişen çatlak sınırı:** gerçek ANSYS'te denendi, sabit sınırdan daha kötü çıktı. Daha iyi test verisi
  olmadan açma.
- **ANSYS tablosunda uyarlanır nokta sıklığı:** kazancı yok denecek kadar az.
- **Titreşim (modal) analizi, Mutfak laboratuvarı:** kullanıcı istemedi.
- **Üç noktalı eğme:** kullanıcı şimdilik atladı.

Bir karar değişirse bu dosyayı da aynı işte güncelle. Bir sayfayı geçmesin; ayrıntının yeri `docs/superpowers/specs/`.
