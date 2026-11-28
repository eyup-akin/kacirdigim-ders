# Kaçırdığım Ders

AI for Campus Hackathon projesi. Kaçırılan dersi, derse giren öğrencilerin ses kayıtlarından
(sunucumuzdaki Whisper ile yazıya dökülür, ses hemen silinir) Gemini ile özet, vurgular ve
sorulara dönüştürür; dersler arası anlamsal arama yapar.

Şema ve API sözleşmesi: [docs/SEMA.md](docs/SEMA.md)

## Çalıştırma
```bash
ssh -f -N -L 8010:172.18.0.3:8000 akin@92.5.124.250   # Whisper tüneli
.venv/bin/uvicorn backend.app:app --reload --port 8000
```
