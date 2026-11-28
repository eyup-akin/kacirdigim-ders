# Kaçırdığım Ders: Sunum metni (3 dakika)

**Konuşmacı A:** Eyüp · **Konuşmacı B:** 0xREISUB
Slaytlar: `frontend/sunum.html` (ok tuşlarıyla geç, `f` tam ekran). Süreler kümülatiftir.

---

## Slayt 1 · Problem (0:00–0:30)

**Açılış (jüri izin verdiyse):**
> **A:** Bu sabah açılış konuşmanızı telefonla kaydettik. Kaçıran biri için şu an hazır bir ders notu var. Az sonra göstereceğiz.

**Yedek açılış (kayıt izni yoksa):**
> **A:** Bu salonda dersi hiç kaçırmamış biri var mı? *(kısa durak)* Yok. Hastalık, staj, yol, nöbet…

> **A:** Kaçırınca ne oluyor? WhatsApp grubuna "notu olan var mı" yazıyorsunuz. Gelen şey bulanık bir tahta fotoğrafı.
> **A:** Hocanın "bu sınavda çıkar" dediği an da hiçbir notta yok.

## Slayt 2 · Çözüm (0:30–0:55)

> **B:** Biz de Kaçırdığım Ders'i yaptık.
> **B:** Derse giren iki üç arkadaşınız telefonla kaydediyor. Kayıtlar birleşiyor, birinin kaçırdığı yeri diğeri tamamlıyor.
> **B:** Kaçıran öğrenci özeti, kavramları, soruları ve "sınavda çıkabilir" vurgularını görüyor. Hocanın tam olarak nerede söylediğini de görüyor.
> **B:** Ders adını bilmesine bile gerek yok. "Kilitlenme nasıl önlenir" yazıyor, sistem hangi ders ve hangi hafta olduğunu buluyor.

## Slayt 3 · Nasıl çalışıyor (0:55–1:25)

> **A:** Ses, kendi Oracle sunucumuzdaki Whisper'a gidiyor. Üçüncü bir firmaya değil.
> **A:** Metin çıktığı anda ses siliniyor. Diske hiç yazılmıyor. KVKK açısından elimizde yalnız metin kalıyor.
> **A:** Gemini aynı haftanın bütün kayıtlarını birlikte okuyor ve tek bir birleşik ders metni çıkarıyor.
> **A:** Vurgu skoru üç sinyalden geliyor: hocanın "bu önemli" gibi ifadeleri, konunun kaç kez tekrarlandığı ve yapay zekânın değerlendirmesi.
> **A:** En sonda da her şey anlamına göre aranabilir hâle geliyor.

## Slayt 4 · Canlı demo (1:25–2:35)

> **B:** *(Ana sayfa)* Ders adını yazmıyorum: "kilitlenme nasıl önlenir".
> **B:** *(Sonuç)* Sistem diyor ki: büyük ihtimalle İşletim Sistemleri dersi. Kısa bir özet ve konunun geçtiği haftalar da var.
> **B:** *(Sonuca tıkla)* Hocanın tam bu cümleyi söylediği satıra geliyoruz.
> **B:** *(Hafta sayfası, 🔥 kartı)* Bunlar sınav adayları. Skorun nereden geldiğini de görüyorsunuz: ipucu, tekrar, yapay zekâ.
> **B:** *(Tam metin, mavi satır)* Mavi satırlar bir kayıtta gürültüden kaybolmuştu, ikinci kayıttan tamamlandı.
> **A:** *(Telefon, Kayıt yükle)* Şimdi canlı bir kayıt alalım. *(10 sn konuş, gönder)*
> **A:** Sunucuya gidiyor, yazıya dökülüyor… ve işte: **ses kaydı silindi**. Şimdi Gemini analiz ediyor.

*(Analiz 30–60 sn sürüyor. Beklerken Slayt 5'e geç, sonra hazır olan notu göster.)*

## Slayt 5 · Değer (2:35–2:55)

> **B:** Öğrenci kaçırdığı dersi dakikalar içinde yakalıyor.
> **B:** Hocaya ek iş yok, vurguladığı şey kaybolmuyor.
> **B:** Kurumun kamera ya da kayıt altyapısı kurmasına gerek yok, ses de saklanmıyor.
> **B:** İşitme engelli bir arkadaşımız için bu, dersin zaman etiketli tam metni demek.

## Slayt 6 · Kapanış (2:55–3:00)

> **A:** Kaçırdığım Ders: kimse dersi kaçırmasın. Teşekkürler.

---

## Jüri soruları ve cevaplar

**Ses kaydı saklanıyor mu? KVKK?**
> Hayır. Ses yalnız bellekte ya da geçici dosyada tutuluyor ve kendi sunucumuzdaki Whisper'a gidiyor. Metin gelince siliniyor; silme `finally` bloğunda, hata olsa da çalışıyor. Ekranda gördüğünüz "Ses silindi" adımı sunucunun onayıyla çıkıyor. Elimizde yalnız ders metni kalıyor.

**Hocanın izni?**
> Kayıt, hocanın izin verdiği derslerde alınmalı. Kurum sürümünde ders bazında hoca onayı ve hocanın notları görüp düzeltebilmesi planlı; bugünkü prototipte yok. Ses zaten saklanmıyor, kimsenin sesi dağıtılmıyor.

**Yapay zekâ yanlış anlarsa? Halüsinasyon?**
> Birleşik metin kayıtlardaki cümleleri koruyor, yeni cümle uydurmuyor. Her satırın hangi kayıttan geldiği ve zaman etiketi duruyor. Özet ya da vurgu şüpheli görünürse öğrenci tek tıkla hocanın gerçek cümlesine gidiyor. Vurgu skoru da yalnız yapay zekâya bağlı değil; hocanın ifadeleri ve tekrar sayısı gibi ölçülebilir sinyaller de var.

**Maliyet?**
> Ses-metin dönüşümü kendi sunucumuzda, ek ücret yok. Analiz Gemini Flash ile yapılıyor; bir ders için maliyet kuruşlar düzeyinde.

**Ölçek?**
> Şu an tek ücretsiz ARM sunucuda, GPU olmadan, ders süresine yakın sürede yazıya dökülüyor (ölçtük: gerçek zamanın ~1,3 katı; 50 dakikalık ders ~65 dakika). Yani ders bitince akşama hazır. Tek bir GPU'da aynı model gerçek zamanın onlarca katı hızlı; bölüm ölçeğine kolayca çıkar.

**İş modeli?**
> Öğrenciye ücretsiz. Bölüm ya da üniversite lisansı satılır; kurum kendi sunucusunda, kendi verisiyle çalıştırır. Erişilebilirlik birimleri için ayrıca değerli.

**Rakiplerden farkı ne? (Otter, Notion AI, ders kaydı sistemleri…)**
> Üç şey: birincisi, birden çok öğrencinin kaydını birleştirip eksikleri tamamlıyoruz. İkincisi, "sınavda çıkabilir" vurgusunu açıklanabilir bir skorla veriyoruz. Üçüncüsü, ders adını bilmeden arayınca hangi derse ait olduğunu çıkarıyoruz. Bir de ses saklanmıyor.

**Gürültülü sınıf?**
> Tam olarak çoklu kaydın çözdüğü sorun bu. Bir kayıtta kaybolan kısmı diğer kayıt tamamlıyor; ekranda mavi satırlarla gösteriyoruz.

---

## Demo için en iyi 3 arama sorgusu (12:40 QA, canlı API)

| Sorgu | Ders tahmini | İlk sonuç | Not |
|---|---|---|---|
| `kilitlenme nasıl önlenir` | İşletim Sistemleri (%68) | İS 3. hafta, Kilitlenme | Ana hikâye. Tıkla → tam metinde satır parlar, mavi "Kayıt 2'den tamamlandı" satırları aynı sayfada. |
| `ACID nedir` | Veritabanı (%94) | VT 3. hafta, seg 7 | En yüksek güven, Gemini özeti eksiksiz geldi. |
| `merge sort karmaşıklığı` | Algoritmalar (%94) | Algo 2. hafta, Böl ve Fethet | Ders adı yazmadan doğru ders. |

- Arama 17–40 sn sürebilir; beklerken "Gemini notları tarıyor" diye konuş.
- Gemini özeti bazen "üretilemedi" dönüyor; arayüz o kartı gizler, ders tahmini ve haftalar yine görünür.
- Konu dışı sorgu (`pizza tarifi`) QA'da backend'i düşürdü; düzeltildiği doğrulanmadan demoda kullanma.
