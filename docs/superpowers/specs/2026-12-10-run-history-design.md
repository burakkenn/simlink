# Eski çalışmaları açma (Geçmiş) — kısa tasarım (2026-12-10)

Kullanıcı önizlemeyi ve üç öneriyi onayladı ("uygun kanka hepsi").

## Ne
- Üst şeritte "Geçmiş" butonu → sol sütunun en üstünde "Geçmiş çalışmalar" kartı: Belgeler\SimLink\runs altındaki
  çalışmalar, en yeni üstte. Sütunlar: tarih, şablon, durumlar (N durum · M tamam), sonuç (Kt ya da F_max aralığı), not
  (taranan ölçüler, "ters çözüm var").
- **Aç**: sonuçlar, grafik, ağ kartı, resimler, CSV ve rapor o klasörden gelir; şablon o çalışmanınkine geçer, ölçü
  kutuları ilk durumun değerleriyle dolar. Çözüm kartında "Eski çalışma açık: <tarih>" + "Son çözüme dön".
  Eski çalışmada ağ sıklaştırma ve ters çözüm yok ("önce yeniden Çöz").
- **Karşılaştır**: o çalışmanın eğrileri şu anki grafiğe gri noktalı çizgi olarak eklenir (bir seferde bir çalışma),
  altında "Kaldır". Yalnızca aynı şablondan çalışmalar.

## Onaylanan kararlar
1. Aç malzemeyi değiştirmez; yeniden Çöz şu an yüklü malzemeyle çözer.
2. Karşılaştırma yalnızca aynı şablon (yuvarlak/yassı/çentikli/plaka kendi içinde).
3. Listeden silme yok.

## Benim kararlarım
- Klasör diskten yeniden kurulur (inputs.json, results.csv, case_XXX_curve.csv, ag_gecmisi.csv, PNG'ler);
  ağ uyarıları ve Richardson ağ geçmişinden yeniden hesaplanır.
- Yalnızca çıktı klasörünün içindeki çalışmalar açılabilir (başka yol 404).
- Yeni bir Çöz eski çalışma görünümünü kapatır; "Son çözüme dön" önceki son çözümü (sıklaştırılabilirliğiyle) geri getirir.
