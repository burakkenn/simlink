# Canlı dene: yükün yönünü ve malzemeyi çözmeden değiştirmek

**Neden:** Çözülmüş bir parçada "yük başka yönden gelseydi", "başka malzeme olsaydı" sorusu bugün her seferinde
yeni bir ANSYS çözümü istiyor. Doğrusal hesapta üç yönün çözümü bütün yönleri verir. Önizleme onaylandı (2026-12-24).

**Yaklaşım (seçilen):** Sonuç ekranında *Canlı dene*. İlk basışta ANSYS aynı ağı X, Y ve Z'de 1000 N ile bir kez çözer
(tek model, üç yük adımı), sonuç çalışma klasöründe `canli.json` olarak kalır; ondan sonrası tarayıcıda toplanır.
Olmayan yollar: her çözüme üç yön eklemek (kullanılmasa da her çözümü uzatır); sunucuda toplamak (sürüklerken geç kalır).

**Hesap:** σ(d, F) = F/1000 · Σ dᵢ σᵢ (altı bileşen, düğüm ortalaması), von Mises toplanmış bileşenlerden; u aynı,
malzeme için E oranıyla. ν değişince gerilme biraz oynar, bu yazılır.
En yüksek değer yalnız "aday" düğümlerden aranır: vm = |B d| Lipschitz olduğundan, sık örneklenmiş yönlerde en yükseğe
yeterince yaklaşmayan bir düğüm hiçbir yönde en yüksek olamaz; geri kalanlar (iç düğümler dahil) dosyaya yazılır.
Sabit yüzeyin kenarı her zamanki gibi ayrı tutulur (`AWAY`).

**Ne zaman:** tek parçalı dosya, aralık yok, tek kuvvet (N), kendi ağırlığı kapalı. Başka durumda neden yazılır.
Ağ sıklaştırılınca eski veri geçersizdir, düğme yeniden çözer. Geçmişten açılan çalışmada veri varsa hemen açılır.

**Ağ:** `ag_001.json` yerel sıklaştırmaları tutar, aynı ağ yeniden örülür. Eski çalışmada bu dosya yoksa önceki ağlar
yeniden çözülerek bulunur.

**Ekran:** onaylanan önizleme. Fark: yön adları her parçada geçerli olsun diye Aşağı, Yukarı, ±X, ±Y ve *Çözülen yön*.
*Bu hâliyle ANSYS'te çöz* yönü, yükü ve malzemeyi alıp olağan çözümü başlatır; bunun için yük serbest yönlü olabilir
(`dir: "v"`, `way: [x, y, z]`).

**Sınırlar:** akmaya kadar geçerli (söylenir); ağ yetersizse kesin karar cümlesi yok; ağ yalnız çözülen yön için
sıklaştırılmıştır (söylenir). Birden çok yük, ağırlık, montaj ve aralık bu işin dışında.
