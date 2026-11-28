# 0xREISUB'un Claude'una verilecek prompt

Aşağıdaki bloğu olduğu gibi kopyalayıp Claude Code'a ver (repo klonlandıktan sonra repo klasöründe aç).

---

Bir hackathondayız (tema: AI for Campus, son commit kesin 14:50, sonrası diskalifiye riski). Projemiz **Kaçırdığım Ders**: derse giremeyen öğrenci, derse giren 2–3 arkadaşının ses kayıtlarından üretilmiş ders notuna ulaşır. Ses bizim Oracle sunucumuzdaki Whisper'da yazıya dökülür ve **hemen silinir (KVKK)**, metni Gemini analiz eder: özet, bölümler, kavramlar, "🔥 sınavda çıkabilir" vurguları, sorular. Aynı haftaya gelen birden çok kayıt birbirinin eksiğini tamamlar. Öğrenci ders adını bilmeden konu arayabilir ("kilitlenme nasıl önlenir"); sistem hangi derse ait olduğunu anlamdan çıkarır ve konunun işlendiği haftaları özetler.

Senin işin: **`frontend/` klasörünün tamamı.** Backend'e ve `data/`'ya dokunma; onları ekip arkadaşının Claude'u yazıyor.

Önce şunları oku:
1. `docs/SEMA.md` — API ve JSON sözleşmesi (tek kaynak).
2. `docs/EKIP.md` — dosya sahipliği, git ritmi, saatler.
3. `docs/MESAJLAR.md` — iki ajanın ortak defteri; her pull'dan sonra oku, en alta ekle.

Yapılacak arayüz (login yok, tek sayfa uygulama, framework'süz: `index.html` + `app.js` + `style.css`, Tailwind CDN serbest, hash tabanlı yönlendirme):
1. **Ana sayfa:** Üstte büyük arama kutusu ("Ne kaçırdın? Örn: kilitlenme nasıl önlenir"), altında ders kartları (ad, hoca, hafta sayısı).
2. **Ders sayfası:** Hafta listesi (1. hafta, 2. hafta…), her birinde başlık, kısa özet, kaç kayıttan birleştirildiği. Üstte "bu derste ara" kutusu (`/api/ara?q=..&ders_id=..`).
3. **Hafta sayfası:** Özet → 🔥 Sınavda çıkabilir kartları (skor çubuğu + "neden" + sinyaller ipucu/tekrar/YZ) → Kavramlar → Kendini sına (cevap tıkla-aç) → **Tam metin** sekmesi (hocanın söylediği her şey, `MM:SS` zaman etiketli; başka kayıttan tamamlanan parçalar (`tamamlandi: true`) farklı renkte, üstünde "Kayıt 2'den tamamlandı" etiketi). Vurgu kartına tıklayınca tam metinde o segmente kaydır ve vurgula.
4. **Kayıt yükle:** Ders + hafta seç, "kaynak" adı (Öğrenci 1 gibi), tarayıcıda **canlı kayıt** (MediaRecorder, webm) ya da dosya seç. Gönderince adım adım ilerleme göster: "Sunucumuza gönderiliyor → Yazıya dökülüyor (Whisper, kendi sunucumuz) → 🗑️ Ses kaydı silindi (KVKK) → Gemini analiz ediyor → Hazır". Bu ekran demonun kalbi; güven veren, şık bir zaman çizelgesi olsun.
5. **Arama sonuçları:** "Bu soru büyük ihtimalle **İşletim Sistemleri** dersine ait (%87)" rozeti, Gemini'nin kısa konu özeti, ardından ilgili haftalar (alıntı + skor), tıklayınca hafta sayfasında ilgili segmente gider.

Tasarım: temiz, modern, Türkçe, turuncu vurgu rengi (#f97316), koyu/açık fark etmez ama okunur; projeksiyonda sunulacak, yazılar büyük olsun. Sunumda 3 dakika var, akış akıcı olmalı.

Çalışma biçimi:
- API hazır olana kadar `frontend/mock/` altına `SEMA.md`'ye birebir uyan sahte JSON'lar koy, `app.js`'te `const API = ""` (aynı origin) ve `MOCK = true` bayrağıyla çalış. Canlı API adresi `docs/MESAJLAR.md`'ye yazılınca bayrağı kapat. Backend aynı zamanda `frontend/`'i `/` adresinden sunacak, yani son hâlde göreli yollar (`/api/...`) yeterli.
- Her 20–30 dakikada `git pull --rebase`, yalnız `git add frontend/ docs/MESAJLAR.md`, commit, push. Force push yok.
- Şemada eksik/yanlış görürsen `docs/MESAJLAR.md`'ye yaz, şemayı kendin değiştirme.
- 14:30'dan sonra yalnız hata düzelt. Son push en geç 14:50.
- Bitince ve önemli her adımda `docs/MESAJLAR.md`'ye kısa durum yaz.
