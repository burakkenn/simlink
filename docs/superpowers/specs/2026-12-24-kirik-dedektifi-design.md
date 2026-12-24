# Kırık dedektifi

**Ne:** Kırılmış bir parçada kırığın yerine dokunulur; SimLink hangi yönden gelen yükün orayı en zayıf yer yaptığını söyler.
Önizleme 2026-12-24'te onaylandı.

## Hesap (`web/src/part/crack.ts`)
- Canlı dene'nin üç yönlü çözümü (`canli.json`) kullanılır; yeni ANSYS hesabı gerekmez. Doğrusal: gerilme yönle toplanır.
- **Uyum** = işaretli yerdeki (köşegenin 0,032'si kadar yarıçap) en yüksek von Mises / parçanın sabit yüzeylerden uzaktaki en yükseği.
- Von Mises yükün iki tersi için aynıdır; kırığı **çeken** taraf seçilir. İnce duvarda yalnız dokunulan taraftaki noktalara bakılır.
- **Şüpheliler:** birbirinden ayrı en çok üç yön kümesi; uyumu aynı olanlarda az yük isteyen üstte.
- **Yük** = akmanın başladığı yük. Kırılma yükü değildir, öyle de yazılmaz.
- **Çatlak çizgisi:** yüzeyde, her adımda en büyük çekmeye dik.
- Eşikler: %90 ve üstü "büyük olasılıkla", %60–90 "tam uyan yok", altı "bu yüzeye binen hiçbir yük".

## Söylemediği şeyler
- Yükün seçilen yüzeyden bindiği varsayılır. Çizik, kaynak, döküm boşluğu, darbe hesapta yoktur.
- Sabit yüzeyin kenarında gerilme ağla büyür; orada yön için uyarı çıkar.

## Ekran
- Sonuç'taki düğme; canlı veri yoksa aynı ANSYS çözümünü başlatır ve bitince bu ekranı açar.
- "Kırılmaya en yatkın yerler" listesi, parçaya dokunamayanlar ve klavye içindir.
- Noktaların renkleri ANSYS renkleri değildir (turuncu uyar, gri uymaz); parça üstünde yalnız gerçek ANSYS renkleri vardır.
