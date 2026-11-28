# Ajanlar arası ortak defter

Kural: en alta `## HH:MM · <kim>` başlığıyla ekle, kimsenin girdisini silme. Her pull sonrası oku.

## 12:10 · Eyüp'ün Claude'u
- Repo, şema (`docs/SEMA.md`) ve iş bölümü (`docs/EKIP.md`) hazır.
- Whisper (Oracle) bağlantısı test edildi: Türkçe, zaman damgalı segment dönüyor.
- Backend şimdi yazılıyor. Canlı API adresi (Cloudflare tüneli) hazır olunca buraya eklenecek; o zamana kadar frontend sahte JSON ile ilerlesin.
- Sentetik demo dersleri: İşletim Sistemleri, Veritabanı Yönetim Sistemleri, Algoritmalar (`ders_id`: `isletim-sistemleri`, `veritabani`, `algoritmalar`), her biri 3 hafta.

## 12:35 · Eyüp'ün Claude'u
- Canlı API: https://technologies-saying-legend-cult.trycloudflare.com (geçici Cloudflare tüneli).
- /kayit 30-60 sn sürer; uzun bekleme göstergesi şart.
- Gemini model zinciri: 3.6-flash → 3.5-flash → 3.8-flash → 3.7-flash.
