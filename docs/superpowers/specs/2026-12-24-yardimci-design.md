# Yardımcı (yapay zekâ) — tasarım

Onay: kullanıcı önizlemeyi 2026-12-24'te onayladı ("böyle daha iyi oldu, kodlamaya başla").

**Amaç:** Her ekranda soru sorulabilsin, istek cümleyle söylenebilsin ("hafiflet ama güvenlik 2'nin altına inmesin").
Yapay zekâ anlar, açıklar, önerir; **sayı hep ANSYS'ten gelir, onaysız hiçbir şey değişmez.**

## Yer
Sağ menünün altındaki boşlukta bir pencere, en sağ altta onu açan ve kapatan tuş. Açıkken menü kısalır (`--dock`) ve
üstünde kaydırılır; soru sorulunca pencere büyür. Sağ menü olmayan ekranlarda sağ altta serbest durur, telefonda alttan açılır.

## Sayıların doğruluğu
Sayfa, ekrandaki bilgileri numaralı bir liste olarak gönderir (`facts`: id, ne, değer, ansys mi). Yapay zekâ sonucu yazmak
yerine `{{id}}` yazar; sayıyı sayfa koyar. Yeşil olan yalnız bunlardır, o yüzden yeşil bir sayı uydurulmuş olamaz.

## Kartlar (yapay zekâ önerir, kullanıcı basar)
- `plan`: hedef (hafif / güçlü), en az güvenlik, değişmeyecek ölçü türleri → Parça doktoru ANSYS'te dener, şarta uyanlar listelenir, biri seçilip uygulanır.
- `load`: yüzey, büyüklük (N, kg, MPa), yön → Yüzeyler ekranına girilir. kg'ı N'a uygulama çevirir.
- `material`: hazır listeden bir malzeme. `show`: doktorun denediği bir değişikliği parçada göster. `open`: bir ekranı aç.
Sayfa her kartı kendi durumuna göre yeniden denetler; uymayan kart gösterilmez.

`doctor.py`'ye `keep` eklenir: değişmeyecek ölçü türleri hiç denenmez, `doktor.json`'da yazılır.

## Hesaplar
- **ChatGPT:** "Sign in with ChatGPT", 127.0.0.1'e dönüş, Responses API, `store: false`, katı JSON şeması. Anahtarlar `%LOCALAPPDATA%\SimLink\yardimci.bin` içinde Windows hesabıyla şifreli (DPAPI).
- **Claude:** bilgisayardaki değiştirilmemiş Claude Code, kendi girişiyle (`-p`, araçsız, ayarsız, geçici boş klasörde). SimLink Claude girişi sunmaz.
- Kapalıyken sunucu da hiçbir yere bir şey göndermez.

**Gider:** soru, sohbet, ekrandaki ölçüler, yüzeyler, malzeme, yük, sonuç sayıları. **Gitmez:** STEP dosyası, dosya ve klasör adları, test verisi.

## Yaklaşımlar
1. *Yapay zekâ cevap + kart önerir, sayfa uygular* (seçilen): her adım görünür, geri alınır. 2. Yapay zekâya araç vermek (kendisi çözer): onaysız iş riski. 3. Yalnız sohbet: isteği işe çeviremez.
