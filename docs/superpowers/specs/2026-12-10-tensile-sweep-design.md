# Çekmede parametre taraması — kısa tasarım (2026-12-10)

Kullanıcı önizlemeyi ve iki öneriyi onayladı ("hepsi uygun").

## Ne
- Plakadaki "Parametre taraması" kartı yuvarlak, yassı ve çentikli çekmede de çıkar (en fazla 2 ölçü).
- Kartta durum sayısı + tahmini süre: yuvarlak/çentikli durum başına 1–2 dk, yassı 10–20 dk (uygulamadaki
  FLAT_SOLVE_MIN ile aynı).
- Grafik: her durumun eğrisi ayrı renk, test eğrileri kesikli. Tek ölçü taranıyorsa altında küçük grafik:
  tepe kuvveti (kN) – taranan ölçü. İki ölçü taranıyorsa ikinci ölçünün her değeri ayrı çizgi.
- Sonuç tablosu, ağ kartı, resimler zaten durum seçiyor; değişmez.

## Onaylanan kararlar
1. Testle karşılaştırma (çentikli: tepe kuvveti farkı + "referanstan sapma"; yuvarlak/yassı: test eğrisinden
   fark) yalnızca taranan ölçüleri tarama öncesi değerlerle (kutulardaki, testten dolan) aynı olan durumda yapılır.
   Diğer durumlarda bu çıktılar ve uyarı yok. Yuvarlak/yassının el formülü (elastik kuvvet) her durumda kalır.
2. Taramalı çözümde ters çözüm kapalı: kart "Ters çözüm için tarama olmadan tek durum çöz." der; sunucu da reddeder.

## Benim kararlarım
- "Testle aynı ölçü" = taranan her parametre tarama öncesi değerine eşit (göreli 1e-9). Tarama aralığı o değeri
  içermiyorsa hiçbir durum testle karşılaştırılmaz.
- Ağı sıklaştır butonu taramalı çözümde de çalışır (her uygun durum bir adım).
