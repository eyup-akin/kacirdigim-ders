# Kaçırdığım Ders: Sunum metni (3 dakika)

**Konuşmacı A:** Eyüp · **Konuşmacı B:** 0xREISUB
Slaytlar: `frontend/sunum.html` (ok tuşlarıyla geç, `f` tam ekran). Süreler kümülatiftir.

---

## Slayt 1 · Problem (0:00–0:25)

**Açılış (jüri izin verdiyse):**
> **A:** Bu sabah açılış konuşmanızı telefonla kaydettik. Kaçıran biri için şu an hazır bir ders notu var. Az sonra göstereceğiz.

**Yedek açılış (kayıt izni yoksa):**
> **A:** Bu salonda dersi hiç kaçırmamış biri var mı? *(kısa durak)* Yok. Hastalık, staj, yol, nöbet…

> **A:** Kaçırınca ne oluyor? WhatsApp grubuna "notu olan var mı" yazıyorsunuz. Gelen şey bulanık bir tahta fotoğrafı.
> **A:** Hocanın "bu sınavda çıkar" dediği an da hiçbir notta yok.

## Slayt 2 · Çözüm (0:25–0:50)

> **B:** Biz de Kaçırdığım Ders'i yaptık.
> **B:** Derse giren iki üç arkadaşınız telefonla kaydediyor. Kayıtlar birleşiyor, birinin kaçırdığı yeri diğeri tamamlıyor.
> **B:** Kaçıran öğrenci özeti, kavramları, soruları ve "sınavda çıkabilir" vurgularını görüyor. Hocanın tam olarak nerede söylediğini de görüyor.
> **B:** Ders adını bilmesine bile gerek yok. "Kilitlenme nasıl önlenir" yazıyor, sistem hangi ders ve hangi hafta olduğunu buluyor.
> **B:** Tahtanın fotoğrafı da nota ekleniyor, not PDF olarak iniyor. Ders İngilizce anlatıldıysa not yine Türkçe.

## Slayt 3 · Nasıl çalışıyor (0:50–1:20)

> **A:** Ses, kendi sunucumuzdaki Whisper'a gidiyor. Üçüncü bir firmaya değil. MIT'nin gerçek ders kayıtlarında, resmî altyazıya göre yüzde 96,5 doğru.
> **A:** 80 dakikalık ders 5 dakikalık parçalara bölünüyor. Her parça yazıya dökülür dökülmez o parçanın sesi siliniyor; bunu ekranda canlı görüyorsunuz. Elimizde yalnız metin kalıyor.
> **A:** Ana model NVIDIA Nemotron 3.5 Super VL, açık ağırlıklı bir model; yedeği Gemini. Bir sağlayıcı düşerse zincirdeki sonraki devreye giriyor, sistem durmuyor. Yazıya dökme de yerel GPU'da: 1 saatlik ders 2–3 dakikada.
> **A:** Önce model kaydın gerçekten bu derse ait olup olmadığına bakıyor; alakasız kayıt reddediliyor.
> **A:** Sonra aynı haftanın bütün kayıtlarını birlikte okuyup tek bir ders metni çıkarıyor, tahta fotoğrafını da okuyor.
> **A:** Vurgu skoru üç sinyalden geliyor: hocanın "bu önemli" gibi ifadeleri, tekrar sayısı ve modelin değerlendirmesi. En sonda her şey anlamına göre aranabiliyor.

## Slayt 4 · Canlı demo (1:20–2:30)

*Sıra önemli: canlı kaydı en başta başlat, analiz sürerken arama ve hafta sayfasını göster.*

> **A:** *(Telefon, Kayıt yükle)* Önce canlı bir kayıt başlatalım. *(20–30 sn konuş, gönder; telefonu bir kenara bırak)*
> **B:** *(Ana sayfa)* Bu arada ben Türkçe soruyorum, ders adı da yok: "fibonacci hesaplamayı hızlandırma".
> **B:** *(Sonuç)* Sistem bunu Algoritmalar dersine bağlıyor. Bu MIT'nin gerçek, İngilizce bir dersi; not Türkçe. 🇬🇧 rozetine bakın.
> **B:** *(Sonuca tıkla)* Hocanın tam bu konuyu anlattığı satıra geliyoruz.
> **B:** *(🔥 kartı)* Bunlar sınav adayları. Skor üç sinyalden: hocanın ifadesi, tekrar, yapay zekâ.
> **A:** *(Telefona dön)* İlerleme çubuğu gerçek. Parça yazıya döküldü… ve **sesi silindi**, satır yeşil. Model analiz ediyor; birazdan hazır.

*(Zaman kalırsa, sırayla: Algoritmalar 4. hafta → 🖼️ Tahta (MIT videosundan Insertion Sort; okunamayan yeri uydurmadan "[okunamadı]" yazdı) → 📄 PDF indir → İS 3. hafta mavi "Kayıt 2'den tamamlandı" satırları. Canlı kayıt bitince notu aç.)*

## Slayt 5 · Değer (2:30–2:42)

> **B:** Öğrenci kaçırdığı dersi dakikalar içinde yakalıyor.
> **B:** Hocaya ek iş yok, vurguladığı şey kaybolmuyor.
> **B:** Kurumun kamera ya da kayıt altyapısı kurmasına gerek yok, ses de saklanmıyor.
> **B:** İşitme engelli bir arkadaşımız için dersin zaman etiketli tam metni; İngilizce anlatılan derste zorlanan arkadaşımız için Türkçe not.

## Slayt 6 · Ürüne dönüşüm ve yol haritası (2:42–2:57)

> **A:** Öğrenciye ücretsiz, kuruma lisans; katkı kredisiyle içerik kendi kendine büyür.
> **A:** Notlar, sınav vurguları, arama ve PDF her öğrenciye ücretsiz; fırsat eşitliğini parayla bozmuyoruz. Ana gelir, kendi sunucusunda çalışan kurum lisansı.
> **B:** Sırada: derste canlı altyazı, hocanın geri bildirimiyle öğrenen vurgu, sınav haritası, Moodle entegrasyonu ve sesli özet.

## Slayt 7 · Kapanış (2:57–3:00)

> **A:** Kaçırdığım Ders: kimse dersi kaçırmasın. Teşekkürler.

---

## Jüri soruları ve cevaplar

**Ses kaydı saklanıyor mu? KVKK?**
> Hayır. Ses yalnız geçici dizinde, 5 dakikalık parçalar hâlinde tutuluyor ve kendi sunucumuzdaki Whisper'a gidiyor. Her parça yazıya dökülünce o parçanın sesi siliniyor, iş bitince tüm geçici dosyalar siliniyor. Ekrandaki "sesi silindi" satırları sunucudan canlı geliyor. Elimizde yalnız ders metni kalıyor. Tahta fotoğrafları saklanıyor, çünkü tahta kişisel veri değil; arayüzde "yüz içeren fotoğraf yüklemeyin" uyarısı var.

**Whisper ne kadar doğru?**
> MIT OCW 6.006'nın gerçek ders kayıtlarında, MIT'nin resmî altyazısıyla karşılaştırdık: yüzde 96,5 doğru, kelime hata oranı yüzde 3,5. 12 dakikalık ses yerel GPU'da 18 saniyede yazıya döküldü.

**Biri alakasız bir ses yüklerse? (yanlış ders, tören, sohbet)**
> Yazıya döküldükten sonra, kaydetmeden önce model metnin seçilen derse ait olup olmadığına bakıyor. İlgisizse kayıt reddediliyor, hiçbir şey kaydedilmiyor; ses zaten silinmiş oluyor. Ekranda gerekçesiyle "🚫 Kayıt reddedildi" kartı çıkıyor, örneğin "Veritabanı dersiyle ilgili görünmüyor, konu: ödül töreni ve staj duyurusu". Kabul edilen kayıtta da "Ders uygunluk kontrolü geçti (%98)" satırı görünüyor.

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
> **Öğrenciye ücretsiz, kuruma lisans; katkı kredisiyle içerik kendi kendine büyür.**
> - Öğrenciye ücretsiz çekirdek: ders notu, 🔥 sınav vurguları, arama, tam metin, PDF. En değerli özelliği parayla kilitlemiyoruz; hikâyemiz fırsat eşitliği.
> - Ana gelir kurum lisansı: bölüm ya da üniversite başına yıllık. Kendi sunucusunda (KVKK, ses dışarı çıkmaz), hoca paneli (onay + düzeltme), ders arşivi, erişilebilirlik birimi entegrasyonu.
> - Opsiyonel düşük fiyatlı Premium: sınav öncesi tekrar planı, kişisel soru bankası, sesli özet.
> - Katkı kredisi: kayıt ya da tahta fotoğrafı yükleyen öğrenci Premium hafta kazanır. "İçeriği kim yükleyecek?" sorusunun cevabı bu.
> - Maliyet: Whisper kendi sunucumuzda, API maliyeti yok; dil modeli açık ağırlıklı Nemotron, kurum kendi GPU'sunda bile çalıştırabilir.

**Sırada ne var?**
> - 🎧 Canlı altyazı modu: derste gerçek zamanlı metin; işitme engelli öğrenciye anında erişim.
> - 👩‍🏫 Hoca geri bildirimiyle öğrenen vurgu: yapay zekâ hocanın yerine değil, yanında.
> - 🗓️ Sınav haritası: dönemin vurgularından otomatik çalışma planı.
> - 🔌 Moodle / ÖBS entegrasyonu.
> - 🔊 Sesli özet (Premium): sunucumuzda Türkçe seslendirme zaten kurulu.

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
| `fibonacci hesaplamayı hızlandırma` | Algoritmalar (%89) | Algo 5. hafta (MIT, İngilizce) | Eyüp'ün testi (13:12). Türkçe soru → İngilizce ders; demo akışının ana sorgusu. |

- Arama 17–40 sn sürebilir; beklerken "model notları tarıyor" diye konuş.
- YZ özeti bazen "üretilemedi" dönüyor; arayüz o kartı gizler, ders tahmini ve haftalar yine görünür.
- Konu dışı sorgu (`pizza tarifi`) QA'da backend'i düşürdü; düzeltildiği doğrulanmadan demoda kullanma.
