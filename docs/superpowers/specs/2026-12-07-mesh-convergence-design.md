# Otomatik ağ yakınsaması — kısa tasarım

**Neden (2026-12-07):** Bugün her durum iki ağla (kaba + 2 kat sık) çözülüyor; ana sonuç %2'den fazla
değişirse yalnız "ağ yetersiz" uyarısı çıkıyor, SimLink ağı kendisi sıklaştırmıyor. Kullanıcı (İTÜ
bitirme / ANSYS kariyeri hedefi) sonucun ağa bağlı olmadığını hem SimLink'in kendisi sağlasın hem de
bunu bir **ağ yakınsama grafiğiyle** görebilsin istedi (seçenek B).

**Görünüm:** onaylanan önizleme `2026-12-07-mesh-convergence-preview.png`.

## Davranış
- Her durum ağ adımı 0, 1, 2, 3 (kullanıcıya "1.–4. ağ") ile sırayla çözülür; her adımda eleman
  boyu yarıya iner (şablonların mevcut `mesh_level` kuralı).
- 2. ağdan itibaren ana çıktı (`main_output`) bir önceki ağa göre değişim ≤ %2 ise durur: o ağ
  **seçilen** ağdır; sonuç, grafik, tablo ve resimler ondandır.
- 4. ağda da > %2 ise durur, 4. ağ seçilir, **"ağ yetersiz"** uyarısı.
- Sık bir ağ çözülemezse (ConvergenceError) bir önceki başarılı ağ seçilir, **"ağ yakınsamadı"**
  uyarısı; resimler doğru ağdan olsun diye seçilen ağ bir kez daha çözülür. 1. ağ çözülemezse bugünkü
  gibi durum "yakınsamadı".
- Ana çıktı yok / 0 ise yakınsama ölçülemez: 2. ağda durur (bugünkü davranış).
- Her ağ için eleman sayısı ve ana çıktı kaydedilir (`mesh`), seçilen adım (`mesh_level`).
- UI: yeni **Ağ yakınsaması** kartı (sonuç grafiğinin altında): eleman sayısı (log) – ana çıktı
  grafiği, seçilen nokta işaretli; altında ağ / eleman sayısı / değer / değişim tablosu ve özet
  cümlesi. Çok durumda "Durum" seçici. Çözüm kartında "Ağ: k. adımda oturdu" (çok durumda özet).
  Sonuçlar tablosunda **ağ adımı** sütunu ("3 ✓" / "4 !"). results.csv'de `ag_adimi`.

## Yaklaşımlar
1. **Runner'da döngü (seçilen):** `_solve_case` ağları sırayla çözer; şablonlar yalnız çıktılarına
   `n_elem` ekler. Tek yerde, tüm şablonlar için.
2. Her şablon kendi döngüsünü yapsın — üç kez aynı kod.
3. Richardson ekstrapolasyonu ile "sonsuz sık ağ" tahmini — öğrenci için anlaşılması zor, sonra eklenebilir.

## Kararlar (Claude)
- Sınır %2 (mevcut `MESH_LIMIT_PCT`), en fazla 4 ağ. F_max grafikte kN, Kt_net birimsiz.
- `n_elem` çıktı tablosunda görünmez (runner `mesh` geçmişine taşır).

## Hedef dışı
- Richardson ekstrapolasyonu, ağ sınırını arayüzden değiştirme, yerel (sadece çentik/delik) sıklaştırma.
