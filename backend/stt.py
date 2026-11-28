"""Whisper (speaches, OpenAI uyumlu) ile konuşmadan metne. Ses diske kalıcı yazılmaz."""
from __future__ import annotations

import os
import subprocess
import tempfile
import threading

import httpx
from dotenv import load_dotenv

load_dotenv()


class STTHatasi(RuntimeError):
    pass


def _form(model: str) -> dict:
    """STT_DIL boşsa language gönderilmez; Whisper dili kendisi algılar."""
    form = {"model": model, "response_format": "verbose_json"}
    dil = (os.getenv("STT_DIL") or "").strip()
    if dil:
        form["language"] = dil
    return form


SON_SUNUCU = threading.local()


def _sunucu_adi(url: str) -> str:
    return "Whisper (yerel GPU)" if (":8011" in url or "trycloudflare.com" in url) else ("Whisper (Oracle sunucu)" if ":8010" in url else f"Whisper ({url})")


def _gonder(veri: bytes, dosya_adi: str, mime: str) -> dict:
    """Önce STT_URL, bağlantı hatası/5xx olursa STT_YEDEK_URL. Kullanılan sunucu SON_SUNUCU.ad'da."""
    load_dotenv(override=True)  # .env değişikliği yeniden başlatmadan geçerli olsun
    model = os.getenv("STT_MODEL", "")
    adresler = [u.strip() for u in (os.getenv("STT_URL", "http://127.0.0.1:8010/v1/audio/transcriptions"),
                                    os.getenv("STT_YEDEK_URL", "")) if u and u.strip()]
    son: STTHatasi | None = None
    for url in dict.fromkeys(adresler):
        try:
            r = httpx.post(url, files={"file": (dosya_adi, veri, mime)}, data=_form(model), timeout=600)
        except httpx.HTTPError as e:
            son = STTHatasi(f"Ses tanıma sunucusuna ulaşılamadı ({_sunucu_adi(url)}): {e}")
            continue
        if r.status_code >= 500:
            son = STTHatasi(f"Ses tanıma hatası {r.status_code} ({_sunucu_adi(url)}): {r.text[:200]}")
            continue
        if r.status_code >= 400:
            raise STTHatasi(f"Ses tanıma hatası {r.status_code}: {r.text[:300]}")
        SON_SUNUCU.ad = _sunucu_adi(url)
        return r.json()
    raise son or STTHatasi("Ses tanıma adresi tanımlı değil")


def _wav_cevir(veri: bytes, uzanti: str) -> bytes:
    """ffmpeg ile geçici dosya üzerinden 16 kHz mono wav; geçici dosyalar finally'de silinir."""
    giris = cikis = None
    try:
        fd, giris = tempfile.mkstemp(suffix=uzanti or ".bin")
        with os.fdopen(fd, "wb") as f:
            f.write(veri)
        fd2, cikis = tempfile.mkstemp(suffix=".wav")
        os.close(fd2)
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", giris, "-ac", "1", "-ar", "16000", cikis],
            check=True, timeout=300,
        )
        with open(cikis, "rb") as f:
            return f.read()
    except (subprocess.SubprocessError, OSError) as e:
        raise STTHatasi(f"Ses dosyası dönüştürülemedi: {e}") from e
    finally:
        for p in (giris, cikis):
            if p and os.path.exists(p):
                os.remove(p)


def _segmentler(js: dict) -> list[dict]:
    segs = []
    for s in js.get("segments") or []:
        metin = (s.get("text") or "").strip()
        if metin:
            segs.append({"bas": round(float(s.get("start", 0)), 2), "son": round(float(s.get("end", 0)), 2), "metin": metin})
    if not segs and (js.get("text") or "").strip():
        segs.append({"bas": 0.0, "son": round(float(js.get("duration") or 0), 2), "metin": js["text"].strip()})
    return segs


def yaziya_dok(veri: bytes, dosya_adi: str = "ses.webm", mime: str = "application/octet-stream") -> list[dict]:
    """Ses baytlarını metin segmentlerine çevirir: [{bas, son, metin}]."""
    return yaziya_dok_dil(veri, dosya_adi, mime)[0]


def yaziya_dok_dil(veri: bytes, dosya_adi: str = "ses.webm", mime: str = "application/octet-stream") -> tuple[list[dict], str]:
    """yaziya_dok gibi; ek olarak Whisper'ın algıladığı dili döndürür (ör. "tr", "en", bilinmiyorsa "")."""
    if not veri:
        raise STTHatasi("Boş ses dosyası geldi")
    uzanti = os.path.splitext(dosya_adi or "")[1].lower()
    try:
        js = _gonder(veri, dosya_adi or "ses.webm", mime)
    except STTHatasi:
        if uzanti == ".wav":
            raise
        js = None
    if js is None or not _segmentler(js):
        if uzanti != ".wav":
            wav = _wav_cevir(veri, uzanti)
            try:
                js = _gonder(wav, "ses.wav", "audio/wav")
            finally:
                del wav
    js = js or {}
    return _segmentler(js), str(js.get("language") or "").strip().lower()
