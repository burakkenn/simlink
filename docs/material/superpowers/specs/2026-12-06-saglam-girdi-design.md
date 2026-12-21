# Sağlam girdi: ekstensometre kopması, birimler, yüzde tahmini

**Neden:** Sağlamlık testinde (validation/robust, 37 gerçek dosya, 5 kaynak) temiz veride sonuçlar laboratuvarla birebir tuttu. Ama gerçek makine dosyalarında MaterialFit **uyarmadan yanlış sonuç** verdi:
- Ekstensometre çıkarılınca uzama sütunu boşalıyor (S355) ya da çöp değerle doluyor (BAM döküm bakır). Sonuçlar: negatif uzama, sünek alaşıma "gevrek" teşhisi, UTS 504 yerine 443 MPa.
- Kuvvet kN, uzama % olarak geliyor; program N/mm bekliyor ve UTS'yi 0.44 MPa buluyor.
- "Gerinim yüzde mi?" sorusu yalnızca "en büyük değer > 1" kuralıyla cevaplanıyor; ekstensometre %1'in altında çıkarılırsa 100 kat hata olur.

Amaç: kullanıcının (kendini geliştirmek için, internetten bulunan verilerle çalışan) bu dosyaları elle düzeltmeden doğru sonuç alması; düzeltilemeyen durumda **açıkça söylenmesi**.

**Onaylanan sıra (2026-12-06):** önce 1–3 (sessiz yanlış sonuçlar), sonra boşaltma döngüleri ve çok bloklu dosyalar, en son küçük kolaylıklar. Bu belge 1–3'ü kapsar.

## 1. Ekstensometre kopması
- **Tespit** (X sütunu üzerinde, Y hâlâ anlamlıyken, yani gerilme o ana kadarki tepenin %50'sinden büyükken):
  - X boşalıyor (NaN) ama Y devam ediyor, ya da
  - X tek adımda o ana kadarki en büyük değerinin %30'undan fazla geri düşüyor (fiziksel olarak imkânsız; boşaltmada geri dönüş yalnızca elastik kısım kadardır), ya da
  - X donuyor: en az 20 nokta boyunca değişmiyor, bu sırada Y %5'ten fazla değişiyor.
- **Devam sütunu varsa** (makinenin kendi uzaması: traverse, stroke, Weg, crosshead…): kopmadan önceki plastik bölgede (X, kopma anındaki değerinin yarısından büyük) X = a·X₂ + b doğrusu uydurulur. Kopmadan sonra X = X_kopma + a·(X₂ − X₂_kopma). Bu, laboratuvarların uyguladığı standart birleştirmedir. Doğru zayıfsa (R² < 0.95 ya da a ≤ 0) birleştirilmez, aşağıdaki gibi kesilir.
- **Devam sütunu yoksa:** eğri kopmada kesilir. Not: "Ekstensometre %x'te bitiyor; sonrası kullanılmadı." Kesilen kısımda gerilme daha da yükseliyorsa ek uyarı: "Gerçek UTS en az y MPa; çekme dayanımı ve uzamalar eksik." (Y sütunu kopmadan sonra da okunabildiği için bu bilinir.)
- **Arayüz:** "Devam sütunu" seçimi, ilk seçenek "yok". Yüklemede isimden tahmin edilir. Birleştirme yalnızca kopma bulunduğunda devreye girer; kopma yoksa bu seçimin hiçbir etkisi olmaz.
- Mühendislik grafiğinde birleştirme noktası kesikli dikey çizgiyle gösterilir.

## 2. Birimler
- Birim, sütun adındaki parantez ya da köşeli parantezden okunur: `Load (kN)`, `Kraft [kN]`, `Load ((kN))`.
- Tanınan birimler:
  - Kuvvet: N, kN, lbf, kgf
  - Gerilme: MPa, N/mm², GPa, kPa, Pa, ksi, psi
  - Uzunluk: mm, m, µm, in
  - Birim şekil: %, mm/mm, m/m, -, µε
- **Kuvvet–Uzama modu:**
  - Y → N.
  - X uzunluksa → mm.
  - X yüzde ya da birim şekilse doğrudan birim şekil olarak kullanılır, L₀ gerekmez (not düşülür).
- **Gerilme–Birim şekil modu:** Y → MPa, X'in birimi % ise 100'e bölünür.
- **Ters seçim:** Gerilme modunda Y kuvvet birimliyse (ya da tersi) okunur bir hata verilir ve doğru mod söylenir.
- **Birimsiz dosya:** bugünkü davranış sürer. Kuvvet modunda en büyük gerilme 2 MPa'nın altındaysa uyarı verilir: "Kuvvet kN olabilir mi?"

## 3. Yüzde tahmini
- Birim varsa birim kullanılır.
- Yoksa "en büyük > 1 → yüzde" kuralı sürer, ama ekstensometre kopması kesildikten **sonra** uygulanır. Böylece çöp değerler kararı bozmaz.
- Birim yokken birim şekil oran sayılmışsa ve bulunan E 5 GPa'nın altındaysa (100 katı metal aralığındaysa) uyarı: "Birim şekil yüzde olabilir."

## Kapsam dışı (sonraki adımlar)
- Boşaltma döngüleri
- Çok bloklu dosyalar
- Okunamayan istisnaların Türkçe mesaja çevrilmesi
- Sütun adı ve uzantı kolaylıkları
- Traverse uzamasında makine esnekliği düzeltmesi

## Doğrulama
`validation/robust/run_robust.py` yeniden koşulur. Beklenenler:
- S355'te kN + % dosyası doğrudan, devam sütunuyla, UTS 504/519 MPa'yı bulmalı.
- BAM bakırda negatif uzama ve sahte "gevrek" teşhisi kalmamalı.
- Rp0.2 ve Rm laboratuvar değerlerinin ±%2'si içinde olmalı.

Her davranışa sentetik birim testi eklenir. Gerçek dosyalar git'e girmez (`validation/raw/`).
