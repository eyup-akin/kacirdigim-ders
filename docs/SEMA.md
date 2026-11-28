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
