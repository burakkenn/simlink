# SimLink yeni arayüz: numune ortada (tasarım)

Kullanıcı 2026-12-22'de tıklanabilir denemeyi ve altı ekranlık önizlemeyi gördü ve beğendi.
Önizlemeler: `img/2026-12-22-yeni-arayuz-1..6.png`. Hareket ve 3D için örnek kod: `2026-12-22-yeni-arayuz-demo.html`.
Denemenin formülleri ve renkleri temsilîdir; uygulamaya **yalnızca ANSYS sonucu** girer.

## Ana fikir
Ekranda tek bir yıldız var: Simülasyon'da havada duran 3D numune, Malzeme'de eğri. Diğer her şey sağda tek satır;
satıra basınca sağ taraf o konuya döner, yıldız yerinde kalır. Bugünkü hiçbir özellik kaybolmaz.

## Ekranlar
1. **Seç:** üç numune (Delikli plaka, Çekme numunesi, Çentikli çekme). Çekme'de Yuvarlak / Yassı seçimi. "Bunu incele".
2. **Ölçüler:** üç ana ölçü kaydırıcı + yazılabilir sayı, altında kaynağı (testten, elle, varsayılan…). Satırlar: Diğer
   ölçüler, Test karşılaştırması (çentikli), Çatlak başlangıcı (plaka hariç), Birden çok ölçü dene. Altta Çöz.
3. **Sonuç:** gerçek ANSYS renkleri numunenin üstünde; eğri üzerinde gezince numune kayıtlı ANSYS adımlarıyla uzar.
   Renk türü: Gerilme, Plastik gerinim, Yer değiştirme. Satırlar: Ağ, Çatlak başlangıcı, Sonuç tablosu, çekmede ters çözüm.
   Raporu kaydet, Ölçülere dön, Klasörü aç, Tabloyu indir.
4. **Satır sayfası:** "‹ Sonuca dön" / "‹ Ölçülere dön", bugünkü kartın içeriği.
5. **Geçmiş:** sağdan açılan liste, numune siluetiyle. Aç, Karşılaştır.
6. **Malzeme:** eğri büyük; E aralığı eğri üstünde iki tutamakla sürüklenir, sayı kutuları satırda kalır.

## Kurallar
- Ana ölçüler: plaka d, W, t · yuvarlak D, Lc, R · yassı W, t, Lc · çentikli d, r, D.
- 3D verisi olmayan çalışma (eski kayıt, WebGL yok, dışa aktarma hatası) bugünkü PNG'yi gösterir. Rapor PNG'leri aynen kalır.
- Plakada gerçek uzama gözle görülmez; çizim abartılır ve ekranda "uzama büyütülerek gösterilir" yazar.
- Renkler: açık `#bfe3d7` zemin, `#0c2b26` yazı, `#2f5a51` ikincil, `#ff6b2c` vurgu; koyu `#10302a`, `#e4f5ef`, `#a5cabf`.
  Renk bandı 9 adım: `#1f3fa8 #1f78d1 #1fb0d8 #2cc9a0 #8bd646 #f0e13a #fbb02a #f4702a #d42a2a`. Yazı tipi Manrope.
- Süzülme yalnızca seçim ve ölçü ekranında; sonuçta numune sabit durur. "Hareketi azalt" açıksa hiçbir şey sallanmaz.
- Masaüstü uygulamasıdır; 1000 px altında sağ panel sahnenin altına iner, ayrı telefon tasarımı yoktur.
