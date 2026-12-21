# UTS sonrası uzatma (Swift–Voce + Z%) — kısa tasarım

**Neden:** ANSYS MISO tablosu UTS'de bitiyor; büyük gerinimli analizlerde ANSYS son değeri düz devam ettiriyor. Kullanıcı tabloyu UTS ötesine uzatmak, labdan kesit daralması (Z%) gelirse uzatmayı gerçek ölçüme bağlamak istiyor (2026-12-03, onaylandı).

**Hedefler**
- Ölçülen gerçek eğriye (UTS'ye kadar, Lüders platosu hariç) Swift `σ = K(ε0+εp)^n` ve Voce `σ = σ0 + Q(1−e^(−bεp))` oturt.
- Uzatma = α·Swift + (1−α)·Voce; son ölçülen noktadan sürekli başlar (fark eklenir: σ_end + [B(ε) − B(ε_end)]).
- Z% verilirse: ε_f = ln(1/(1−Z)), σ_ort = σ_müh,kopma/(1−Z), Bridgman düzeltmesi, a/R için Le Roy: a/R = 1.1(ε_f − ε_u). α bu noktadan geçecek şekilde çözülür (doğrusal), [0,1] dışındaysa sınırlanır + uyarı.
- Z% yoksa α = 0.5 + "tahmin" uyarısı; kullanıcı α'yı kaydırıcıyla değiştirebilir.
- Grafik: ölçülen düz, uzatma kesikli, Swift/Voce soluk; Z noktası işaretli.
- Tablo εp = max(1.0, ε_pf)'ye kadar; ekranda "Kaynak" (ölçüldü/tahmin) sütunu; CSV ve APDL iki sütun kalır.

**Hedef dışı:** ANSYS ile ters çözüm (SimLink'e), boyun eğriliğini fotoğraftan ölçme, Swift/Voce dışı modeller.

**Yaklaşımlar:** (A, seçildi) Swift–Voce zarfı + Z% ile α — belirsizliği gösterir, veri gelince sıkılaşır. (B) Hollomon'u düz uzatmak — tek tahmin, belirsizliği gizler. (C) Ters FE — en doğrusu ama ayrı proje (SimLink).

**Builder'a kalanlar (Claude kararları):** Le Roy katsayısı 1.1; uzatmada ≤10 ek tablo noktası; Swift/Voce uyumu başarısızsa uzatma yapılmaz, uyarı verilir; Z% geçersizse (≤0, ≥100 veya ε_f ≤ ε_u) yok sayılır + uyarı.
