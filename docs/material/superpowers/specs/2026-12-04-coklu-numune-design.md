# Çoklu numune (aynı malzemenin birden fazla deneyi)

**Neden:** Tek deney yanıltabilir (Al 6061'de E, numuneden numuneye 56–71 GPa). Kullanıcı birkaç deneyi birlikte yükleyip ortalamayı görmek ve ANSYS'e onu göndermek istiyor.

**Onaylanan davranış (2026-12-04)**
- 1 dosya: ekran bugünkü gibi. 2+ dosya birlikte: ana ekranda ortalama, `ortalama ± sapma` ve arkada gri tek tek eğriler.
- Yanda **Numuneler (n)** tuşu: kısa liste açar; numuneye basınca ana ekranda onun eğrisi; "Ortalama" ile geri dönüş. Tik kaldırılırsa numune ortalamaya girmez. Uygulama kendiliğinden numune atmaz.
- ANSYS'e ekranda görünen gider (ortalama ya da seçili numune).

**Yaklaşımlar:** (A) ortalamaya en yakın tek numuneyi göndermek, basit ama tek deney; (B) eğrilerin ortalaması. Kullanıcı B'yi seçti.

**Hesap (`materialfit/average.py`)**
- Sayılar: numunelerin ortalaması ve örneklem standart sapması (n−1).
- Pekleşme eğrisi: her numunenin kendi E'siyle bulunan gerçek σ–εp eğrisi, en erken incelen numunenin bittiği yere kadar ortalanır; sonrası Swift–Voce uzatması ("tahmin").
- Gevrek kopan numune E/UTS ortalamasına girer, akma ve tabloya girmez (not düşülür).

**Yapan kişinin kararları:** A₀/L₀/sütun/E aralığı numuneye özel (ortalama ekranında değiştirilirse hepsine yazılır); ν, Z, α ortak. En fazla 30 dosya. Okunamayan dosya atlanır ve söylenir. UTS sapması %15'i geçerse "aynı malzeme mi?" uyarısı.

**Kapsam dışı:** sonradan numune ekleme, sıcaklık/hız serileri, Excel'de çok sayfa.
