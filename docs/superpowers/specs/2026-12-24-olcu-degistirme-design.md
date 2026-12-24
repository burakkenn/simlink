# Kendi parçanın ölçülerini değiştirme

Onay: etkileşimli önizleme, 2026-12-24.

## Ne yapar
STEP dosyasından açılan tek parçanın delik/mil çapı, yuvarlatma yarıçapı, düz yüzeyinin yeri ve keskin kenarları
SimLink içinde değişir; parça yeni hâliyle çözülür, yeni hâli STEP olarak kaydedilebilir. Kullanıcının dosyası değişmez.

## Yaklaşımlar
- **Seçilen: yüzeyler üzerinde doğrudan değişiklik** (Gmsh içindeki OpenCASCADE). STEP dosyasında ölçü listesi yoktur;
  yüzey silinip yerine yenisi konur. Her dosyada çalışır, ek program istemez.
- CAD programını uzaktan sürmek: yalnız o programı olanda çalışır.
- Ağı büküp germek: küçük değişiklikler dışında ağı bozar, STEP çıktısı vermez.

## Kararlar
- `sizes`: anahtar -> mm. `f7`: 7 numaralı yüzey (çap, yarıçap ya da kayma; yarıçap 0 = yuvarlatma kalkar),
  `e2-5-0`: 2 ile 5 arasındaki ilk kenara yeni yuvarlatma. Hep **dosyadaki** parçaya, sabit bir sırayla uygulanır;
  böylece geri almak bir anahtarı silmektir ve sıra sonucu değiştirmez.
- Yüzeyler dosyadaki numarasını korur; sabitlenen ve yüklenen yerler ölçü değişince kaybolmaz. Yeni yuvarlatmalar
  10000'den, köşe parçaları 20000'den başlar.
- Sığmayan ölçü reddedilir, ekranda son geçerli hâl kalır.
- Açık duran tek bir Gmsh süreci (`Bench`) kaydırıcıya yetişir; ANSYS çözümü eskisi gibi ayrı süreçte ağ örer.
- Çözüm klasöründe `parca.*` çözülen parça, `parca_dosya.*` dosyadaki parçadır.
- Montajlar kapsam dışı.

## Ölçü aralığı
Onay: etkileşimli önizleme, 2026-12-24. Seçili ölçü 2-20 değerde, tek çalışmada çözülür.

- `sweep`: `{keys, values}`; öbür ölçüler `sizes` içindeki gibi kalır. Her değerin kendi şablonu vardır (`SweepTemplate`),
  çalıştırıcı değerleri ayrı durumlar olarak görür; biri çözülemezse öbürleri kalır.
- Sığmayan değer çözümden önce söylenir (`/api/part/fits`); tutulan ya da yüklenen yüzey bir değerde kayboluyorsa çözüm başlamaz.
- Klasörde `parca.*` aralıktan önceki parça, `olcu_00N.*` her değerdeki parçadır.
- Akmadan sonrası aralıkta hesaplanmaz: "Bu ölçüyü kullan" ile tek başına çözülür.
