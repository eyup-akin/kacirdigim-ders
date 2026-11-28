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
> **B:** Tahtanın fotoğrafı da nota ekleniyor, not PDF olarak iniyor. Ders İngilizce anlatıldıysa not yine Türkçe.

## Slayt 3 · Nasıl çalışıyor (0:55–1:25)

> **A:** Ses, kendi sunucumuzdaki Whisper'a gidiyor. Üçüncü bir firmaya değil.
> **A:** 80 dakikalık ders 5 dakikalık parçalara bölünüyor. Her parça yazıya dökülür dökülmez o parçanın sesi siliniyor; bunu ekranda canlı görüyorsunuz. Elimizde yalnız metin kalıyor.
> **A:** Ana model NVIDIA Nemotron 3.5 Super VL, açık ağırlıklı bir model; yedeği Gemini. Bir sağlayıcı düşerse zincirdeki sonraki devreye giriyor, sistem durmuyor. Yazıya dökme de yerel GPU'da: 1 saatlik ders 2–3 dakikada.
> **A:** Model aynı haftanın bütün kayıtlarını birlikte okuyup tek bir ders metni çıkarıyor, tahta fotoğrafını da okuyor.
> **A:** Vurgu skoru üç sinyalden geliyor: hocanın "bu önemli" gibi ifadeleri, tekrar sayısı ve modelin değerlendirmesi. En sonda her şey anlamına göre aranabiliyor.

## Slayt 4 · Canlı demo (1:25–2:35)

> **B:** *(Ana sayfa)* Ders adını yazmıyorum: "kilitlenme nasıl önlenir".
> **B:** *(Sonuç)* Sistem diyor ki: büyük ihtimalle İşletim Sistemleri dersi. Kısa bir özet ve konunun geçtiği haftalar da var.
> **B:** *(Sonuca tıkla)* Hocanın tam bu cümleyi söylediği satıra geliyoruz.
> **B:** *(Hafta sayfası, 🔥 kartı)* Bunlar sınav adayları. Skorun nereden geldiğini de görüyorsunuz: ipucu, tekrar, yapay zekâ.
> **B:** *(Tam metin, mavi satır)* Mavi satırlar bir kayıtta gürültüden kaybolmuştu, ikinci kayıttan tamamlandı.
> **A:** *(Telefon, Kayıt yükle)* Şimdi canlı bir kayıt alalım. *(10 sn konuş, gönder)*
> **A:** İlerleme çubuğu gerçek. Parça yazıya döküldü… ve işte: **sesi silindi**, satır yeşile döndü. Şimdi model analiz ediyor.

*(Analiz 30–60 sn sürüyor. Beklerken Slayt 5'e geç, sonra hazır olan notu göster. Zaman kalırsa: hafta sayfasında 📄 PDF indir'e bas ya da tahta fotoğrafını göster.)*

## Slayt 5 · Değer (2:35–2:55)

> **B:** Öğrenci kaçırdığı dersi dakikalar içinde yakalıyor.
> **B:** Hocaya ek iş yok, vurguladığı şey kaybolmuyor.
> **B:** Kurumun kamera ya da kayıt altyapısı kurmasına gerek yok, ses de saklanmıyor.
> **B:** İşitme engelli bir arkadaşımız için dersin zaman etiketli tam metni; İngilizce anlatılan derste zorlanan arkadaşımız için Türkçe not.

## Slayt 6 · Kapanış (2:55–3:00)

> **A:** Kaçırdığım Ders: kimse dersi kaçırmasın. Teşekkürler.

---

## Jüri soruları ve cevaplar

**Ses kaydı saklanıyor mu? KVKK?**
> Hayır. Ses yalnız geçici dizinde, 5 dakikalık parçalar hâlinde tutuluyor ve kendi sunucumuzdaki Whisper'a gidiyor. Her parça yazıya dökülünce o parçanın sesi siliniyor, iş bitince tüm geçici dosyalar siliniyor. Ekrandaki "sesi silindi" satırları sunucudan canlı geliyor. Elimizde yalnız ders metni kalıyor. Tahta fotoğrafları saklanıyor, çünkü tahta kişisel veri değil; arayüzde "yüz içeren fotoğraf yüklemeyin" uyarısı var.

**Hocanın izni?**
> Kayıt, hocanın izin verdiği derslerde alınmalı. Kurum sürümünde ders bazında hoca onayı ve hocanın notları görüp düzeltebilmesi planlı; bugünkü prototipte yok. Ses zaten saklanmıyor, kimsenin sesi dağıtılmıyor.

**Yapay zekâ yanlış anlarsa? Halüsinasyon?**
> Birleşik metin kayıtlardaki cümleleri koruyor, yeni cümle uydurmuyor. Her satırın hangi kayıttan geldiği ve zaman etiketi duruyor. Özet ya da vurgu şüpheli görünürse öğrenci tek tıkla hocanın gerçek cümlesine gidiyor. Vurgu skoru da yalnız yapay zekâya bağlı değil; hocanın ifadeleri ve tekrar sayısı gibi ölçülebilir sinyaller de var.

**Maliyet?**
> Ses-metin dönüşümü kendi sunucumuzda, ek ücret yok. Analizde açık ağırlıklı Nemotron kullanıyoruz, yedek Gemini Flash; ikisi de ucuz, açık ağırlıklı model istenirse kurumun kendi sunucusunda da çalışır.

**Ölçek?**
> Şu an tek ücretsiz ARM sunucuda, GPU olmadan, ders süresine yakın sürede yazıya dökülüyor (ölçtük: gerçek zamanın ~1,3 katı; 50 dakikalık ders ~65 dakika). Yani ders bitince akşama hazır. Yerel GPU'da ölçtük: RTX 4060 dizüstü ekran kartında 8 dakika 39 saniyelik kayıt 20 saniyede yazıya döküldü, gerçek zamanın ~25 katı; 1 saatlik ders ~2–3 dakika. GPU yoksa kendi Oracle sunucumuza otomatik düşer. Bölüm ölçeğine GPU ve paralel işçiyle çıkar.

**Bir yapay zekâ servisi çökerse?**
> Model zinciri var: Nemotron 3.5 Super VL ana model, düşerse Gemini sürümleri sırayla devreye giriyor. Sistem durmuyor, öğrenci farkı görmüyor.

**İş modeli?**
> Öğrenciye ücretsiz. Bölüm ya da üniversite lisansı satılır; kurum kendi sunucusunda, kendi verisiyle çalıştırır. Erişilebilirlik birimleri için ayrıca değerli.

**Rakiplerden farkı ne? (Otter, Notion AI, ders kaydı sistemleri…)**
> Üç şey: birincisi, birden çok öğrencinin kaydını birleştirip eksikleri tamamlıyoruz. İkincisi, "sınavda çıkabilir" vurgusunu açıklanabilir bir skorla veriyoruz. Üçüncüsü, ders adını bilmeden arayınca hangi derse ait olduğunu çıkarıyoruz. Bir de ses saklanmıyor, tahta da nota giriyor.

**Gürültülü sınıf?**
> Tam olarak çoklu kaydın çözdüğü sorun bu. Bir kayıtta kaybolan kısmı diğer kayıt tamamlıyor; ekranda mavi satırlarla gösteriyoruz.

---

## Demo için en iyi 3 arama sorgusu (12:40 QA, canlı API)

| Sorgu | Ders tahmini | İlk sonuç | Not |
|---|---|---|---|
| `kilitlenme nasıl önlenir` | İşletim Sistemleri (%68) | İS 3. hafta, Kilitlenme | Ana hikâye. Tıkla → tam metinde satır parlar, mavi "Kayıt 2'den tamamlandı" satırları aynı sayfada. |
| `ACID nedir` | Veritabanı (%94) | VT 3. hafta, seg 7 | En yüksek güven, YZ özeti eksiksiz geldi. |
| `merge sort karmaşıklığı` | Algoritmalar (%94) | Algo 2. hafta, Böl ve Fethet | Ders adı yazmadan doğru ders. |

- Arama 17–40 sn sürebilir; beklerken "model notları tarıyor" diye konuş.
- YZ özeti bazen "üretilemedi" dönüyor; arayüz o kartı gizler, ders tahmini ve haftalar yine görünür.
- Konu dışı sorgu (`pizza tarifi`) QA'da backend'i düşürdü; düzeltildiği doğrulanmadan demoda kullanma.
