"""Yerel GPU Whisper sunucusu (OpenAI uyumlu /v1/audio/transcriptions, verbose_json).

Backend aynı sözleşmeyle konuştuğu için .env'de yalnız STT_URL değişir:
  STT_URL=http://127.0.0.1:8011/v1/audio/transcriptions
Çalıştır: gpu-stt/calistir.sh
Ses yalnız geçici dosyada tutulur, yazıya dökülünce silinir.
"""
import os
import subprocess
import tempfile

import numpy as np
import threading
import time

from fastapi import FastAPI, File, Form, UploadFile
from faster_whisper import WhisperModel

MODEL = os.environ.get("GPU_STT_MODEL", "deepdml/faster-whisper-large-v3-turbo-ct2")
model = WhisperModel(MODEL, device="cuda", compute_type="float16")
kilit = threading.Lock()  # tek GPU, istekleri sırala
app = FastAPI(title="Yerel GPU Whisper")
GIZLI = os.environ.get("GPU_STT_GIZLI", "")


@app.middleware("http")
async def tunel_korumasi(istek, sonraki):
    """Cloudflare tünelinden gelen istek yalnız gizli yol önekiyle kabul edilir; yerel istekler serbest."""
    from fastapi.responses import PlainTextResponse
    if "cf-connecting-ip" in istek.headers:
        on = f"/{GIZLI}"
        if not GIZLI or not istek.url.path.startswith(on + "/"):
            return PlainTextResponse("bulunamadı", status_code=404)
        istek.scope["path"] = istek.url.path[len(on):]
    return await sonraki(istek)


@app.get("/saglik")
def saglik():
    return {"durum": "hazir", "model": MODEL, "cihaz": "cuda"}


@app.post("/v1/audio/transcriptions")
def yaziya_dok(file: UploadFile = File(...), model_adi: str = Form(None, alias="model"),
               language: str = Form(None), response_format: str = Form("json")):
    son = os.path.splitext(file.filename or "")[1] or ".bin"
    fd, yol = tempfile.mkstemp(suffix=son)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(file.file.read())
        t0 = time.time()
        # PyAV sürüm uyumsuzluğunu atlamak için sesi ffmpeg ile 16 kHz mono float'a çöz (bellekte)
        ham = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", yol, "-f", "f32le",
                              "-ac", "1", "-ar", "16000", "-"], capture_output=True, check=True).stdout
        ses = np.frombuffer(ham, dtype=np.float32)
        with kilit:
            segs, bilgi = model.transcribe(ses, language=language or None, vad_filter=True, beam_size=5)
            segmentler = [{"id": i, "start": s.start, "end": s.end, "text": s.text} for i, s in enumerate(segs)]
        metin = "".join(s["text"] for s in segmentler).strip()
        return {"text": metin, "language": bilgi.language, "duration": bilgi.duration,
                "segments": segmentler, "islem_sn": round(time.time() - t0, 2)}
    finally:
        try:
            os.remove(yol)
        except OSError:
            pass
