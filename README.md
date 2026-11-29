# Kaçırdığım Ders

**AI for Campus Hackathon — 1.lik (28 Kas 2026)**

Kaçırdığın dersi, derse giren arkadaşlarının ses kayıtlarından öğren. Öğrenciler dersi telefondan
kaydeder ya da dosya yükler; ses Whisper ile yazıya dökülür ve **hemen silinir**. Aynı haftanın 2-3
kaydı birleştirilip birbirinin eksiği tamamlanır; LLM özet, bölümler, kavramlar, sorular ve "hoca burayı
vurguladı" işaretleri üretir. Tahta fotoğrafları okunur ve ilgili ders anına bağlanır. Tüm dersler
arasında anlamsal arama yapılır ("kilitlenme nasıl önlenir?" → hangi ders, hangi hafta, hangi an).

Şema ve API sözleşmesi (tek kaynak): [docs/SEMA.md](docs/SEMA.md)

## Mimari

FastAPI backend (`backend/`) statik frontend'i (`frontend/`) de sunar; veritabanı yok, her şey
`data/` altında JSON. Yükleme hemen bir iş kimliği döner; tek işçili kuyruk (`isler.py`, kayıtları
`data/isler.json`'da kalıcı) sesi ffmpeg ile 5 dk'lık parçalara böler, her parçayı Whisper'a gönderip
sesini siler (`stt.py`, uzun segmentleri ~8 sn'lik parçalara böler); ders uygunluk kontrolü (`ilgi.py`)
ilgisiz kaydı reddeder; analiz (`analiz.py`, `llm.py` zinciri: NVIDIA → Gemini) birleşik metni ve
notları çıkarır; vurgu skoru (`vurgu.py`: ipucu ifadeler + TF-IDF tekrar + LLM puanı) hesaplanır;
metin ve tahta içerikleri iki embedding indeksine (`arama.py`: Gemini birincil, NVIDIA yedek) yazılır.

```
tarayıcı ──ses──▶ POST /kayit ──▶ iş kuyruğu ──▶ ffmpeg parçala ──▶ Whisper (parça sesi silinir)
                      │                                                    │
                      └─ is_id ◀── GET /api/isler/{id} (2 sn'de bir)       ▼
                                 ders uygunluk (LLM) ──▶ analiz (LLM) ──▶ vurgu ──▶ indeks
tahta fotoğrafı ──▶ POST /foto ──▶ görsel LLM ──▶ tahta[] (+ segment eşleşmesi, TF-IDF)
arama ──▶ GET /api/ara ──▶ Gemini embedding → NVIDIA embedding → kelime eşleşmesi
```

## Yerel çalıştırma

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # sistemde ffmpeg de gerekli
# .env dosyasını oluştur (değişkenler aşağıda)
```

Whisper için iki seçenek:

1. **Oracle sunucusundaki Whisper (varsayılan)**, SSH tüneliyle
   (`STT_URL=http://127.0.0.1:8010/v1/audio/transcriptions`):
   ```bash
   ssh -f -N -o ExitOnForwardFailure=yes -L 8010:172.18.0.3:8000 akin@92.5.124.250
   ```
   CPU'da çalışır, yavaştır (20 sn ses ≈ 25 sn).
2. **Yerel GPU Whisper (opsiyonel)**, `gpu-stt/` (faster-whisper large-v3-turbo, CUDA):
   ```bash
   python3 -m venv gpu-stt/.venv
   gpu-stt/.venv/bin/pip install fastapi uvicorn python-multipart faster-whisper nvidia-cublas-cu12 nvidia-cudnn-cu12
   gpu-stt/calistir.sh          # 127.0.0.1:8011
   ```
   `.env`: `STT_URL=http://127.0.0.1:8011/v1/audio/transcriptions`, Oracle tünelini `STT_YEDEK_URL` yap.
   `GPU_STT_GIZLI` yalnız GPU sunucusu bir tünelle (ör. Cloudflare) dışarı açılırsa gerekir:
   tünelden gelen istekler yalnız `/<GPU_STT_GIZLI>/...` önekiyle kabul edilir; yerel istekler serbesttir.

Backend:
```bash
.venv/bin/uvicorn backend.app:app --port 8000     # http://127.0.0.1:8000
```
Kapatmak: `fuser -k 8000/tcp`. Birim testleri (ağ/LLM çağrısı yok):
`.venv/bin/python -m unittest -v tests.test_duzeltmeler`.

## Sunucu kurulumu (Oracle, Docker)

Uygulama, Whisper'ın (speaches) çalıştığı `hermes-net` Docker ağına katılır; Whisper'a konteyner
adıyla ulaşır, tünel gerekmez.

```bash
docker network ls | grep hermes-net          # dış ağ, önceden var olmalı
cp .env .env.sunucu                           # sunucu değerleriyle düzenle, ör.
#   STT_URL=http://whisper:8000/v1/audio/transcriptions
docker compose up -d --build
```

- `docker-compose.yml`: port yalnız `127.0.0.1:8003`'e açılır (Docker iptables kuralları UFW'yi atlar;
  dışarıya yalnız Nginx bakar), `kd-data` volume'u `/app/data`'ya bağlanır (iş kaydı `data/isler.json`
  da burada kalıcı), ilk açılışta imajdaki demo verisi kopyalanır (`docker-baslat.sh`), bellek sınırı 1 GB.
- Nginx (TLS ile) alan adını `127.0.0.1:8003`'e yönlendirir. Ses yüklemesi 300 MB'a kadar:
  ```nginx
  location / {
      proxy_pass http://127.0.0.1:8003;
      proxy_set_header Host $host;
      proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
      client_max_body_size 300m;
  }
  ```
- NVIDIA yedek indeksini sıfırdan kurmak: `docker exec kacirdigim-ders python scripts/nvidia_indeksle.py`.

## .env değişkenleri

| Değişken | Ne işe yarar |
|---|---|
| `GEMINI_API_KEY` | Gemini (LLM + birincil embedding) |
| `GEMINI_MODEL`, `GEMINI_YEDEK_MODELLER` | `LLM_ZINCIRI` boşsa kullanılan Gemini modelleri (virgülle) |
| `GEMINI_EMBED_MODEL` | Gemini embedding modeli (varsayılan `gemini-embedding-001`) |
| `NVIDIA_API_KEY` | NVIDIA Build (LLM, görsel LLM, yedek embedding) |
| `NVIDIA_URL`, `NVIDIA_EMBED_MODEL` | NVIDIA uç noktası ve embedding modeli (varsayılanlar kodda) |
| `LLM_ZINCIRI` | Denenecek modeller sırası, ör. `nvidia:<model>,gemini:<model>` |
| `STT_URL` | Birincil Whisper (OpenAI uyumlu `/v1/audio/transcriptions`) |
| `STT_YEDEK_URL` | Bağlantı hatası/5xx olursa denenecek Whisper |
| `STT_MODEL` | Whisper sunucusuna gönderilen model adı |
| `STT_DIL` | Boş = dili Whisper algılar; ör. `tr` sabitler |
| `GPU_STT_MODEL`, `GPU_STT_GIZLI` | Yalnız `gpu-stt/` için: model ve tünel yol öneki |

Gizli anahtarlar `.env` / `.env.sunucu` dosyalarında kalır; ikisi de git'e girmez.

## Demo verisi ve lisans

- `data/dersler/` altında üç ders: İşletim Sistemleri ve Veritabanı (sentetik Türkçe metin,
  `scripts/yukle_sentetik.py`), Algoritmalar (1-3. hafta sentetik; 4-5. hafta gerçek ders sesinden).
  Hafta 90-99 test içindir; test sonunda `DELETE /api/dersler/{ders}/haftalar/{n}` ile silinir.
- Algoritmalar 4. ve 5. hafta, tahta fotoğrafı ve `ornek-ses/` içindeki sesler **MIT OpenCourseWare 6.006
  Introduction to Algorithms (Fall 2011)** derslerinden alınmıştır; lisans **CC BY-NC-SA 3.0**
  (ayrıntı: [ornek-ses/KAYNAK.md](ornek-ses/KAYNAK.md)). Yalnız ticari olmayan demo ve test amaçlı
  kullanılır; türev içerik aynı lisansla paylaşılmalıdır.
