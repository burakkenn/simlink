# SimLink: birkaç parçalı montaj (tasarım)

Kullanıcı 2026-12-24'te etkileşimli önizlemeyi iki bağlantı seçeneğiyle onayladı ve tasarımdan sonra beklemeden kodlamaya
geçilmesini istedi. `2026-12-23-kendi-parcan-step-design.md` geçerlidir; burada yalnız montajın getirdiği farklar var.

## Amaç
"Kendi parçan" birkaç parçalı STEP dosyasını da açar. Her parçanın kendi malzemesi olur, birbirine değen parçalar ya
yapışık ya da ayrılabilir sayılır, sonuç parça parça gösterilir. Başarı ölçüsü aynı: sessizce yanlış sayı yok.

## Denemenin gösterdiği
Alüminyum taban, çelik braket, iki cıvata, iki somun; 2000 N, tek ağ, gerçek ANSYS:

| | Hepsi yapışık | Taban–braket ayrılabilir |
|---|---|---|
| Braket | 171 MPa | 172 MPa |
| Cıvata | 11,7 MPa | 189 MPa |
| Yer değiştirme | 0,236 mm | 0,345 mm |
| Çözüm | 6 s | 71 s |

Yalnız yapışık olsaydı cıvatalar yanlışlıkla güvenli görünürdü. Bu yüzden iki seçenek birlikte gelir.

## Yollar
| Yol | Artısı | Eksisi |
|---|---|---|
| **Parçaları ortak yüzeylerinden böl, ortak ağ ör, ayrılabilir yüzeyde düğümleri ikiye ayır (seçilen)** | Yapışık yer gerçekten süreklidir, temas yüzeyleri birebir oturur, başlangıç boşluğu olmaz | Parçalar tam değmeli; boşluklu montaj bağlanmaz |
| Her parçaya ayrı ağ, her yerde temas elemanı | Küçük boşluğu kapatabilir | Yapışık hesap da yavaşlar, tolerans seçmek gerekir |
| Yalnız yapışık | En basit | Cıvatada yanıltır |

## Kurallar
- **Parçalar:** en çok 30 katı gövde. Ad STEP'ten; yoksa "1. parça". Hacmi, alanı ve atalet momentleri aynı olanlar tek
  satırdır ve aynı malzemeyi alır. Adları "Cıvata 1", "Cıvata 2" ise satır "Cıvata (2 adet)" olur.
- **Bağlantılar:** ortak yüzeyi olan her çift. Aynı tür çiftler tek satırdır. Başta hepsi yapışıktır; ayrılabilir seçimi kullanıcınındır.
  Yalnız kenardan ya da noktadan değen parçalar bağlı sayılmaz.
- **İç içe geçen parçalar** (ör. dişi çizilmemiş cıvata): ortak hacim küçük parçaya verilir ve ekranda söylenir.
- **Tutulma:** her parça, yapışık bağlantılar üzerinden sabit bir yüzeye ulaşmalı. Ulaşmıyorsa çözülmez, hangi parça olduğu söylenir.
- **Ayrılabilir yüzey:** CONTA174/TARGE170, başlangıç boşluğu sıfır, sürtünme 0,15 (*benim kararım*), küçük yer değiştirme. Cıvata ön sıkması yok.
  Boşluksuz ve ön yüksüz olduğu için sonuç yükle orantılıdır; "Yükü uygula" kaydırıcısı ve güvenlik katsayısı geçerli kalır.
- **Gerilme** her parçada yalnız kendi elemanlarından ortalanır: iki malzemenin sınırında ortalama alınmaz.
- **İzlenen değer:** her parçada, sabit yüzeylerden ve birleşim yüzeylerinin kenar çizgisinden, parçanın kendi köşegeninin %4'ünden uzak en yüksek
  gerilme. En çok zorlanan parça, akmasına en yakın olandır; ağ onun için sıklaştırılır. Kenarlardaki en yüksek değer ayrıca söylenir.
- **Karar:** önce akmayı aşan parça; sonra akması girilmemiş parça; sonra oturmamış ağ; sonra kenar; sonra "Dayanıyor". Değeri oturmamış ama akmasının
  yarısının altındaki parça kararı bozmaz, yanında "yaklaşık" yazar (*benim kararım*).
- **Uyarı:** hiç ayrılabilir bağlantı yoksa "cıvatalar gerçekte daha çok zorlanır"; varsa "sıkma kuvveti hesapta yok".
- **Akmadan sonrası** montajda sunulmaz, nedeni yazar.

## Ekranlar
Hazırlıkta malzeme satırının yerinde "Parçalar ve bağlantılar". Açılan sayfada parçalar (3D'de listedeki renkle boyanır, dokununca öne çıkar,
"Değiştir" bugünkü Malzeme sayfasını açar) ve bağlantılar. Yüzey adlarının başında parça adı. Sonuçta karar cümlesi, parça tablosu (gerilme, güvenlik);
satıra basınca yalnız o parça renkli kalır, gerisi soluklaşır. Sayı etiketi, cümlede adı geçen parçanın tepe noktasındadır. Tek parçalı dosyada hiçbir şey değişmez.

## Yapı
`mesher.py` böler, adları, çiftleri ve gövde başına elemanları verir; `simlink/part/assembly.py` düğümleri ayırır ve denetimleri yapar; `template.py`
gövde başına malzeme ve temasla çözer. Parça başına sonuçlar çalışma klasöründe `parcalar.json` dosyasındadır. Eski çalışmalar açılmaya devam eder. Rapor parça
tablosunu ve bağlantıları da yazar.

## Denetim
Bölünmüş kirişin yapışık hâli tek parçayla aynı çıkmalı; iki malzemeli çubuk kuramla; ayrılabilir çift çekilince ayrılmalı, basılınca yük taşımalı; braket montajı
yukarıdaki tabloyla.
