# Uçtan uca test raporu (GÖREV 15)

**Ne zaman:** 28.11.2026, 14:01–14:08 · **Kim:** 0xREISUB'un Claude'u · **Nasıl:** kara kutu (API + arayüz)

- **A:** demo (dizüstü, GPU), `https://technologies-saying-legend-cult.trycloudflare.com`
- **B:** canlı ürün (Oracle), `https://hecaokul.eyupakin.com.tr`

**Test sesleri** `flite` TTS ile üretildi, hepsi İngilizce:
- merge sort anlatımı, 28 sn;
- çikolatalı kek tarifi, 23 sn;
- graf/sıralama anlatımı, 5 dk 30 sn;
- boş dosya, 0 bayt.

Tahta görseli PIL ile çizildi (Dijkstra). Kullanılan bütçe: 9 arama (B'de 4, A'da 5) ve 7 yükleme (A'da 5, B'de 2). A'daki yüklemeler 4 ses (biri boş dosya) ve 1 tahta fotoğrafı.

| # | Test | A | B | Süre | Not |
|---|---|---|---|---|---|
| 1 | Ana sayfa, ders listesi, hafta sayfaları | ✓ | ✓ | <1 sn | 3 ders, Algoritmalar 5 hafta. Algoritmalar 4. ve 5. hafta: `dil=en`, 🇬🇧 rozeti, Türkçe özet. İşletim Sistemleri 3. hafta: 4 mavi "Kayıt 2'den tamamlandı" segmenti. Algoritmalar 4. hafta tahtası `/medya/...t1.jpg`: 200, image/jpeg. İki sunucu da güncel frontend'i (son düzeltmeler, 7 slayt) sunuyor. |
| 2 | Arama | ✓ | ✓ | 11–18 sn | kilitlenme → İşletim Sistemleri %68, 3. hafta seg 20. fibonacci → Algoritmalar %89, 5. hafta seg 145. ACID → Veritabanı %94, 3. hafta seg 7. pizza → "🤷 Kayıtlı derslerde bulunamadı" (1,3 sn). Hafta bağlantısı Tam metin sekmesini açıp segmente kaydırıyor ve vurguluyor (B'de 5. hafta seg 145 ile denendi). |
| 3 | Ders içi arama | ✓ | test edilmedi | 18 sn | A'da Algoritmalar sayfasından "merge sort": `ders_id` süzgeci çalışıyor, ders tahmin kartı gizli, 5 sonucun hepsi Algoritmalar. B'de arama bütçesi için atlandı. |
| 4 | Kısa ses → Algoritmalar 40. hafta | ✓ | ✓ | A 47 sn, B 92 sn | "Parça 1/1 … sesi silindi", "Tüm ses parçaları … silindi", "Ders uygunluk kontrolü geçti (%95, konu: Merge Sort)", Nemotron, vurgu, indeks. ⚠️ A'da Whisper 28 sn'lik sesi **1 segment** döndürdü (B'de 7). Tam metin tek satır kalıyor; zaman etiketleri seyrek. |
| 5 | Uzun ses (5,5 dk) → Algoritmalar 41. hafta | ✓ | test edilmedi | 151 sn | "2 parçaya bölündü", Parça 1/2 (88 segment) ve 2/2 (6 segment), ikisinde de "sesi silindi". İlerleme: 0 (kuyrukta, diğer işlerin arkasında 47 sn) → 0.05 → 0.7 (12 sn içinde, GPU hızlı) → 0.72 → 0.9 → 1.0. Gerçekçi; analiz en uzun adım. B'de bütçe için atlandı. |
| 6 | İlgisiz ses → Veritabanı 42. hafta | ✓ | ✓ | A 53 sn, B 138 sn | durum=hata: "…ilgili görünmüyor (uygunluk %0). Kaydın konusu: Çikolatalı kek pişirme tarifi… Kayıt kaydedilmedi, ses zaten silindi." İki ortamda `/api/dersler/veritabani` hâlâ [1,2,3], 42. hafta GET 404. Arayüzde "🚫 Kayıt reddedildi" kartı sahte iş ile doğrulandı. Canlı adımlar listesindeki "Hata: … silindi" satırı yeşil KVKK satırı gibi görünüyordu; **düzeltildi** (frontend). |
| 7 | Tahta fotoğrafı → Algoritmalar 40. hafta | ✓ | test edilmedi | 25 sn | Okundu, başlık "Dijkstra Algoritması", `/medya/algoritmalar/hafta-40/t1.jpg`. `ilgili_segment_no=null`: tahta Dijkstra, ders metni merge sort, eşleşme olmaması doğru. "İlgili segmente git" bu turda test edilemedi; 13:05'teki testte çalışmıştı (00:18). |
| 8 | PDF (Algoritmalar 4. hafta) | test edilmedi | ✓ | — | Headless Chrome `--print-to-pdf`, 18 sayfa. Sıra: başlık + rozetler, YZ özeti, 🔥 vurgular, kavramlar, 🖼️ tahta (görsel + okunan metin), sorular (cevaplar açık), tam metin. Üst çubuk ve düğmeler gizli. "PDF indir" düğmesinin açtığı yazdırma penceresi otomasyonla açılamadı; aynı CSS kullanılıyor. |
| 9 | Mobil (375×812) | test edilmedi | ✓ | — | Yükle (ders ve hafta yan yana, büyük kayıt düğmesi, 3 mod), hafta sayfası (rozetler, PDF düğmesi, sekmeler), arama (%94 kartı dikey): taşma yok. Gerçek telefonda mikrofon kaydı **test edilemedi** (tarayıcı paneli mikrofonu engelliyor). |
| 10 | sunum.html | test edilmedi | ✓ | — | 7 slayt, 1/7…7/7, 1280×720'de taşma yok. 3. slaytta yeni "Ders uygunluk" adımıyla 7 kutu sıkışıyordu; **düzeltildi** (aralıklar daraltıldı). Ok tuşu ve boşlukla geçiş daha önce elle denendi. |
| 11 | Hata durumları | ✓ | ✓ | — | Olmayan ders → 404 "'yok' adlı ders bulunamadı". Olmayan hafta → 404 "39. hafta için henüz kayıt yok". 0. hafta → 400. Boş dosya → 400 "Boş ses dosyası geldi". Arayüz bunları ham JSON yerine `detail` metniyle gösteriyordu ("400: {…}"); **düzeltildi**. |
| 12 | Temizlik | ✓ | ✓ | — | A'da 40. hafta (2 indeks parçası + medya) ve 41. hafta (14 parça) silindi. B'de 40. hafta silindi. 42–45. haftalar hiç oluşmamıştı (404). Son durum iki ortamda da İşletim Sistemleri 3, Veritabanı 3, Algoritmalar 5 hafta. |

## Bu turda düzeltilen frontend hataları

Hepsi push edildi.
1. API hata mesajlarında ham JSON yerine `detail` metni: `38fb224`.
2. Canlı adımlar listesinde "Hata: … ses zaten silindi" satırı yeşil KVKK satırı gibi görünüyordu: `b73d249`.
3. 3. slayt akışı 7 adıma sığacak şekilde sıkılaştırıldı: `6813934`.

## Backend'e not

Düzeltilmedi, yalnız bildiriliyor.
- **A'da kısa seste tek segment:** Whisper (yerel GPU) 28 sn'lik kaydı 1 segment döndürdü, B 7 segment. Tam metnin zaman etiketi ve vurgu → segment kaydırma bu yüzden kaba kalıyor. Yerel Whisper'ın segment bölme ayarına bakılabilir.
- **B'de süreler uzun:** reddetme 138 sn, kısa ses 92 sn. Oracle CPU Whisper + kuyruk; demo A'dan yapılacağı için sorun değil.
- **Kuyruk sıralı:** aynı anda gelen işler sırayla bekliyor; uzun ses diğer işlerin arkasında 47 sn bekledi. Demoda canlı kaydı tek başına gönderin.

## Test edilemeyenler

- **B'de uzun ses, tahta, ders içi arama:** kota bütçesi için atlandı.
- **Gerçek telefon ve mikrofonla canlı kayıt:** test tarayıcısı mikrofonu engelliyor. Demo öncesi bir kez telefondan denenmeli.
- **"PDF indir" düğmesinin tarayıcıda açtığı yazdırma penceresi:** otomasyonla açılamıyor. Çıktı aynı yazdırma CSS'iyle headless Chrome'da doğrulandı.
