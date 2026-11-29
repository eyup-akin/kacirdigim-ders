# Kaçırdığım Ders — Veri şeması ve sözleşme (tek kaynak)

Tüm alt işler bu dosyaya uyar. Değişiklik gerekiyorsa önce bu dosya güncellenir.

## Akış

1. Öğrenci tarayıcıdan ses kaydeder ya da dosya yükler (`POST /api/dersler/{ders_id}/haftalar/{hafta}/kayit`).
2. Backend sesi **yalnız bellekte / geçici dosyada** tutar, Oracle'daki Whisper'a gönderir
   (`STT_URL`, OpenAI uyumlu `/v1/audio/transcriptions`, `response_format=verbose_json`, `language=tr`).
3. Metin gelir gelmez ses **silinir** (geçici dosya `finally` içinde silinir; diske kalıcı yazılmaz). Yanıtta `ses_silindi: true`.
4. Aynı ders/hafta için birden çok kayıt (2–3 öğrenci) olabilir. Her kayıt `kayitlar[]` içine ham transkript olarak eklenir.
5. Analiz (Gemini + sistem promptu) o haftanın **tüm kayıtlarını birlikte** okur:
   eksikleri birbirinden tamamlayarak tek bir **birleşik ders metni** ve analiz üretir.
6. Vurgu skoru (ipucu ifadeler + TF-IDF tekrar + LLM) hesaplanır.
7. Birleşik metin parçalara bölünür, Gemini embedding ile indekslenir.

## Dosya düzeni

```
data/
  dersler.json                      # ders listesi
  dersler/<ders_id>/hafta-01.json   # hafta kaydı (aşağıda)
  indeks.json                       # embedding indeksi (aşağıda)
```

### data/dersler.json
```json
[{"id": "isletim-sistemleri", "ad": "İşletim Sistemleri", "hoca": "Dr. Öğr. Üyesi Örnek Hoca", "renk": "#f97316"}]
```

### data/dersler/<ders_id>/hafta-NN.json
```json
{
  "ders_id": "isletim-sistemleri",
  "hafta": 3,
  "baslik": "Kilitlenme (Deadlock)",
  "kayitlar": [
    {
      "id": "k1",
      "kaynak": "Öğrenci 1",
      "eklenme": "2026-11-28T12:30:00+03:00",
      "sure_sn": 182.4,
      "segmentler": [{"bas": 0.0, "son": 4.2, "metin": "..."}]
    }
  ],
  "birlesik_metin": [
    {"no": 1, "bas": 0.0, "son": 4.2, "metin": "...", "kaynak": "k1", "tamamlandi": false}
  ],
  "ozet": "3-5 cümlelik özet",
  "bolumler": [{"baslik": "...", "ozet": "...", "bas_no": 1, "son_no": 12}],
  "kavramlar": [{"terim": "...", "tanim": "..."}],
  "vurgular": [
    {"metin": "Hocanın vurguladığı cümle", "neden": "Hoca 'sınavda çıkar' dedi; konu 4 kez tekrarlandı",
     "skor": 0.92, "sinyaller": {"ipucu": 1.0, "tekrar": 0.7, "llm": 0.9}, "segment_no": 17, "zaman": "02:31"}
  ],
  "sorular": [{"soru": "...", "cevap": "...", "tur": "klasik"}],
  "tamamlamalar": [{"segment_no": 23, "aciklama": "Kayıt 1'de gürültü vardı, Kayıt 2'den tamamlandı"}],
  "guncellendi": "2026-11-28T12:31:00+03:00"
}
```

- `birlesik_metin[].tamamlandi = true`: bu parça başka bir kayıttan eksik tamamlamak için alındı (arayüzde farklı renk).
- `zaman`: `MM:SS`, metindeki konumu gösterir. **Ses saklanmaz**; tıklayınca tam metinde o satıra gidilir.

### data/indeks.json
```json
{"model": "gemini-embedding-001",
 "parcalar": [{"ders_id": "...", "hafta": 3, "segment_bas": 1, "segment_son": 8, "metin": "...", "vektor": [0.01, ...]}]}
```

## API (FastAPI, `backend/app.py`)

| Yöntem | Yol | Dönüş |
|---|---|---|
| GET | `/api/dersler` | ders listesi + her dersin hafta sayısı |
| GET | `/api/dersler/{ders_id}` | ders + hafta özetleri (`hafta`, `baslik`, `ozet`, `kayit_sayisi`) |
| GET | `/api/dersler/{ders_id}/haftalar/{hafta}` | hafta JSON'u (tam) |
| POST | `/api/dersler/{ders_id}/haftalar/{hafta}/kayit` | multipart `ses` + `kaynak` → `{"ses_silindi": true, "adimlar": [...], "hafta": {...}}` |
| POST | `/api/dersler/{ders_id}/haftalar/{hafta}/metin` | JSON `{"kaynak","segmentler"}` — sentetik veri için, STT'yi atlar |
| GET | `/api/ara?q=...&ders_id=` | `{"tahmin_ders": {"id","ad","guven"}, "ozet": "...", "haftalar": [{"ders_id","hafta","baslik","alinti","skor","segment_no"}]}` |

Frontend `frontend/` altında statik dosyalar; backend bunları `/` adresinden sunar.

## Ortam (.env)
`GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_EMBED_MODEL`, `STT_URL`, `STT_MODEL`.
STT için önce tünel: `ssh -f -N -L 8010:172.18.0.3:8000 akin@92.5.124.250`.

---

## v2 eklemeleri (12:40) — uzun ders, iş kuyruğu, tahta fotoğrafı

### Uzun ders: arka plan işi
`POST /api/dersler/{ders_id}/haftalar/{hafta}/kayit` artık **hemen** döner (bekletmez):
```json
{"is_id": "a1b2c3", "durum": "kuyrukta"}
```
Backend sesi ffmpeg ile ~5 dk'lık parçalara böler (yalnız geçici dizinde), parçaları sırayla Whisper'a gönderir, zaman damgalarını kaydırarak birleştirir, **her parça yazıya dökülünce o parçanın sesini siler**, sonunda tüm geçici dosyaları siler. Sonra analiz, vurgu, indeks.

`GET /api/isler/{is_id}`:
```json
{"is_id": "a1b2c3", "durum": "yazıya_dokuluyor",
 "ilerleme": 0.4,
 "adimlar": ["Ses alındı (48 MB, geçici)", "5 parçaya bölündü", "Parça 1/5 yazıya döküldü, sesi silindi", "..."],
 "ses_silindi": false,
 "hata": null,
 "hafta": null}
```
- `durum`: `kuyrukta` → `yazıya_dokuluyor` → `analiz` → `tamam` | `hata`
- `ilerleme`: 0–1. Yazıya dökme 0–0.7, analiz 0.7–0.95, kayıt 1.0.
- `ses_silindi: true` yalnız tüm ses parçaları silinince.
- `tamam` olunca `hafta` tam hafta JSON'u.
- Frontend 2 sn'de bir sorgular.

`GET /api/isler` → son işlerin listesi (en yeni üstte).

### Tahta fotoğrafı
`POST /api/dersler/{ders_id}/haftalar/{hafta}/foto` (multipart `foto`, `kaynak`) → `{"is_id": ...}` (aynı iş kuyruğu).
Gemini görsel modeli tahtayı okur: yazılar, formüller, şema açıklaması. Hafta JSON'una:
```json
"tahta": [{"id": "t1", "kaynak": "Öğrenci 2", "eklenme": "...", "dosya": "/medya/<ders_id>/hafta-03/t1.jpg",
           "baslik": "Bankacı algoritması örneği", "metin": "Tahtadaki yazılar/formüller (Markdown)",
           "aciklama": "Şemanın ne anlattığı, derste hangi konuyla ilgili olduğu",
           "ilgili_segment_no": 18}]
```
- Fotoğraf `data/medya/` altında saklanır (tahta fotoğrafı kişisel veri değildir; yüz varsa kullanıcı sorumlu — arayüzde uyarı).
- `GET /medya/...` statik sunulur.
- Tahta içeriği arama indeksine de eklenir.
- Hafta sonradan yeniden analiz edilirse `tahta` korunur.

### Demo sıfırlama
`DELETE /api/dersler/{ders_id}/haftalar/{hafta}` → hafta dosyası, medyası ve indeks parçaları silinir.

### PDF
Backend'de yok; frontend tarafında (yazdırma CSS'i + "PDF indir" butonu, `window.print()` ya da istemci tarafı kütüphane).

### v2 uygulama notları (13:05, backend ajanının raporundan)
- İş nesnesi ek alanlar: `tur`, `ders_id`, `hafta_no`, `olusturma`; bitince hafta JSON'u `hafta` alanında.
- `POST /api/dersler/{id}/haftalar/{n}/yeniden-analiz` → `{is_id}`; mevcut kayıt ve tahtaları korur.
- Hafta ve kayıtta `dil` alanı (Whisper otomatik algılar; `STT_DIL` boş = otomatik).
- `/api/ara` yanıtında `yontem` (v3'te güncellendi, aşağıda); özet üretilemezse `"Özet üretilemedi."`.
- Tahta `metin` alanı düz metin.
- .env: `STT_URL` (yerel GPU), `STT_YEDEK_URL` (Oracle), `STT_DIL`, `LLM_ZINCIRI`, `NVIDIA_API_KEY`.
- ~~Bellek içi kuyruk, yeniden başlatmada işler kaybolur~~ → v3: kalıcı iş kaydı.

---

## v3 (29 Kas, hackathon sonrası bakım)

### Arama yöntemi
`/api/ara` yanıtında `yontem`: `embedding-gemini` | `embedding-nvidia` | `kelime`.
Sıra: Gemini sorgu embeddingi → hata/kota (429) olursa NVIDIA → o da yoksa kök eşleşmesi.

### NVIDIA embedding yedek indeksi
`data/indeks-nvidia.json`: `data/indeks.json` ile aynı biçim, model `nvidia/nemotron-3.5-embed-8b`
(`NVIDIA_EMBED_MODEL`). `indeksle`, `tahta_indeksle`, `hafta_sil` iki indekse birden yazar; biri
düşerse diğeri yine yazılır. Sıfırdan kurmak: `.venv/bin/python scripts/nvidia_indeksle.py [--sadece <ders_id>] [--kuru]`
(Gemini indeksine ve kotasına dokunmaz).

### Ders uygunluk kontrolü (`backend/ilgi.py`)
Ses yazıya döküldükten sonra, **kayıt yazılmadan önce** tek LLM çağrısı: metin seçilen dersin anlatımı mı?
`puan < 0.35` ya da `ilgili: false` ise iş `hata` ile biter, hafta dosyasına hiçbir şey yazılmaz. `hata` biçimi:
```
Bu kayıt <Ders adı> dersiyle ilgili görünmüyor (uygunluk %<puan>). Kaydın konusu: <konu>. <gerekçe> Kayıt kaydedilmedi, ses zaten silindi.
```
8 kelimeden kısa metin: `Kayıtta anlaşılır bir konuşma bulunamadı (ses boş ya da çok kısa).`
LLM'e ulaşılamazsa kayıt **reddedilmez**; adımlara `Ders uygunluk kontrolü yapılamadı, kayıt kabul edildi (...)` düşülür.
Geçerse adım: `Ders uygunluk kontrolü geçti (%95, konu: ...)`. `/metin` ucu (sentetik veri) bu kontrolü atlar.

### Uzun Whisper segmentlerinin bölünmesi (`backend/stt.py`, `segmentleri_bol`)
Duraklamasız konuşmada Whisper 20-30 sn'lik tek segment döndürebiliyor. Segmentler döndürülmeden önce:
- Süresi **12 sn'yi aşan** ve metni yoğun (≥ 6 karakter/sn) segment ~8 sn hedefle (en çok ~10 sn) bölünür:
  önce cümle sonu (`. ? ! …`), yetmezse virgül/`;`/`:`, o da yoksa kelime sayısı.
- Zaman, parçaların karakter uzunluğuna orantılı dağıtılır; ilk parça özgün `bas`, son parça özgün `son` ile.
- Kısa segmentlere ve seyrek metinli uzun segmentlere (süre çoğunlukla sessizlik; orantılı zaman yanıltır) dokunulmaz.
- `kayitlar[].segmentler` bölünmüş hâli tutar. Bölme olursa iş adımında görünür:
  `Parça 1/1 yazıya döküldü (..., 9 segment; 6 Whisper segmentinden uzunlar bölündü), sesi silindi`.

### Tahta ↔ segment eşleşmesi (LLM'siz yeniden hesap)
`tahta[].ilgili_segment_no` her `depo.hafta_yaz` çağrısında (yeni kayıt birleşmesi, `/yeniden-analiz`)
güncel `birlesik_metin`e göre yeniden hesaplanır: tahta `baslik + metin` ile her segment arasında TF-IDF
kosinüs (vurgu kök analizörü, ı→i katlama, `[okunamadı]` atılır, 10+ segmentte segmentlerin %30'undan
fazlasında geçen terimler yok sayılır). En iyi skor ≥ 0.18 ise o segmentin `no`'su, değilse `null`.
İstisna: fotoğraf ilk eklendiğinde görsel modelin seçtiği numara korunur (metin değişmemiştir).

### Kalıcı iş kaydı (`backend/isler.py`)
- İş kayıtları `data/isler.json`'da (gitignore'da), her durum/adım değişikliğinde atomik yazılır, **son 100 iş**.
- `hafta` alanı dosyaya yazılmaz; dosyada yalnız `ders_id` + `hafta_no` (+ `sira`).
  `GET /api/isler/{id}`: `durum == "tamam"` ise `hafta` depodan okunup eklenir (hafta silindiyse `null`);
  diğer durumlarda `null`. `GET /api/isler` listesinde `hafta` yok.
- Açılışta dosya okunur; `tamam`/`hata` olmayan işler `hata` olur. `kayit` işi için `hata`:
  `Sunucu yeniden başladı, iş yarım kaldı; lütfen kaydı tekrar yükleyin. Ses zaten silinmişti.`
  (`ses_silindi: true`; açılışta artık geçici ses dizinleri de silinir). `foto` ve `yeniden_analiz` için
  benzer metin (fotoğrafı tekrar yükleyin / yeniden analizi tekrar başlatın). Yarım iş yeniden çalıştırılmaz.
- Bulunamayan iş: 404 `İş bulunamadı (yalnız son 100 iş saklanır)`.

### Hafta aralığı
Geçerli hafta 1-99 (dosya adı `hafta-NN`). 90-99 test haftaları için ayrılmıştır; testten sonra `DELETE` ile silinir.
