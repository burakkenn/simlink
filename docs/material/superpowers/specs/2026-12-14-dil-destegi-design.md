# Türkçe / İngilizce dil desteği (MaterialFit ve SimLink)

**Amaç:** Arayüz, grafikler, mesajlar ve raporlar iki dilde; üstte TR | EN düğmesi; seçim kaydedilir, geçiş anında olur.

**Hedef değil:** Hesap, birim, dosya okuma, ANSYS'e giden dosyalar ve SimLink çalışma klasörünün biçimi değişmez.

## Yaklaşım
- Kodda yazan Türkçe metin kaynaktır ve aynı zamanda anahtardır. İngilizceler tek dosyada: `i18n/en.json` (bölüm → Türkçe → İngilizce).
- Arayüz (`web/src/lib/i18n.svelte.ts`) ve Python (raporlar) aynı dosyayı okur.
- `t('… {n} …', { n })`: arayüzün kendi yazıları. `tr(metin)`: sunucudan gelen hazır Türkçe cümle; kalıba göre çevrilir.
  Sunucu Türkçe göndermeye devam ettiği için dil değişince yeniden hesap gerekmez ve eski çalışmalar da çevrilir.
- Yer tutucular: `{ad}` olduğu gibi kalır, `{*ad}` içindeki cümle de çevrilir, `{@ad}` sütun adıdır (yalnızca "Sütun 3"
  gibi otomatik adlar çevrilir), `{#n}` rakamla başlar. Aynı yazının iki anlamı varsa anahtarın sonuna ` @@bağlam` eklenir.
- Uygulamanın içinde kimlik olarak kullanılan Türkçe değerler ("uyarı", "tamam", "bitti" …) değişmez, yalnızca gösterirken çevrilir.

Değerlendirilip seçilmeyenler: (1) her mesaja kod + parametre vermek — eski çalışma dosyalarındaki cümleleri çeviremez ve
analiz kodunun her yerini değiştirir; (2) sunucunun istek diline göre yanıt vermesi — dil değişince yeniden hesap gerekir.

## Yeni bir yazı eklerken
1. Yazıyı kodda Türkçe yaz: arayüzde `t('…')`, sunucuda düz metin.
2. `i18n/en.json` içine İngilizcesini ekle. Unutulursa testler (Python ve Vitest) eksik cümleyi adıyla söyler.

## Ayrıntılar
- Dil `settings.json` içinde temanın yanında durur; eski dosyalar geçerlidir, varsayılan Türkçedir.
- Sayılar: Türkçede ondalık virgül, İngilizcede nokta (MaterialFit). Değerler aynıdır.
- Raporlar o an seçili dilde çıkar. SimLink kontur resimleri iki dilde kaydedilir; eski çalışmaların resimleri Türkçe kalır.
