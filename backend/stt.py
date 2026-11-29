"""Whisper (speaches, OpenAI uyumlu) ile konuşmadan metne. Ses diske kalıcı yazılmaz."""
from __future__ import annotations

import math
import os
import re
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


UZUN_SN = 12.0   # bundan uzun segment bölünür
HEDEF_SN = 8.0   # hedef parça süresi
MAKS_SN = 10.0   # bir parçanın tahmini en çok süresi
YOGUN_KPS = 6.0  # karakter/sn; altındaki uzun segment sessizlik ağırlıklıdır, bölünmez
_CUMLE_RE = re.compile(r"(?<=[.?!…])\s+")
_VIRGUL_RE = re.compile(r"(?<=[,;:])\s+")


def _kelimeyle_bol(metin: str, maks_kar: float, hedef_kar: float) -> list[str]:
    """Noktalama yoksa: kelime sayısına göre eşit parçalar."""
    if len(metin) <= maks_kar:
        return [metin]
    kelimeler = metin.split()
    n = max(1, min(len(kelimeler), math.ceil(len(metin) / hedef_kar)))
    boy = math.ceil(len(kelimeler) / n)
    return [" ".join(kelimeler[i:i + boy]) for i in range(0, len(kelimeler), boy)]


def _metni_parcala(metin: str, sure: float) -> list[str]:
    """Metni cümle sonu → virgül → kelime sırasıyla ~HEDEF_SN'lik (en çok ~MAKS_SN) parçalara böler."""
    kps = len(metin) / sure  # karakter / saniye (süre karakter uzunluğuyla orantılı varsayılır)
    maks_kar, hedef_kar = MAKS_SN * kps, HEDEF_SN * kps
    birimler: list[str] = []
    for cumle in _CUMLE_RE.split(metin):
        if len(cumle) <= maks_kar:
            birimler.append(cumle)
            continue
        for v in _VIRGUL_RE.split(cumle):
            birimler.extend(_kelimeyle_bol(v, maks_kar, hedef_kar))
    parcalar: list[str] = []
    for b in (b.strip() for b in birimler):
        if not b:
            continue
        if parcalar and len(parcalar[-1]) + 1 + len(b) <= maks_kar:
            parcalar[-1] += " " + b
        else:
            parcalar.append(b)
    # çok kısa son parça (< ~3 sn) öncekine eklenir; birleşik parça UZUN_SN'yi aşmamalı
    if (len(parcalar) > 1 and len(parcalar[-1]) < 0.4 * hedef_kar
            and len(parcalar[-2]) + 1 + len(parcalar[-1]) <= UZUN_SN * kps):
        son = parcalar.pop()
        parcalar[-1] += " " + son
    return parcalar


def segmentleri_bol(segs: list[dict]) -> list[dict]:
    """UZUN_SN'yi aşan segmenti ~6-10 sn'lik parçalara böler; zamanı karakter uzunluğuna orantılı dağıtır.

    Kısa segmentlere dokunulmaz. Seyrek metinli uzun segment (< YOGUN_KPS karakter/sn; çoğu sessizlik)
    de bölünmez: orada orantılı zaman yanıltıcı olur. Parçaların ilki özgün `bas` ile başlar,
    sonuncusu özgün `son` ile biter.
    """
    sonuc = []
    for s in segs:
        bas, son, metin = float(s["bas"]), float(s["son"]), s["metin"]
        sure = son - bas
        if sure <= UZUN_SN or len(metin) < YOGUN_KPS * sure:
            sonuc.append(s)
            continue
        parcalar = _metni_parcala(metin, sure)
        if len(parcalar) < 2:
            sonuc.append(s)
            continue
        toplam = sum(len(p) for p in parcalar)
        t, birikim = bas, 0
        for i, p in enumerate(parcalar):
            birikim += len(p)
            bitis = son if i == len(parcalar) - 1 else bas + sure * birikim / toplam
            sonuc.append({**s, "bas": round(t, 2), "son": round(bitis, 2), "metin": p})
            t = bitis
    return sonuc


def _segmentler(js: dict) -> list[dict]:
    return segmentleri_bol(_ham_segmentler(js))


def _ham_segmentler(js: dict) -> list[dict]:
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
    if js is None or not _ham_segmentler(js):
        if uzanti != ".wav":
            wav = _wav_cevir(veri, uzanti)
            try:
                js = _gonder(wav, "ses.wav", "audio/wav")
            finally:
                del wav
    js = js or {}
    ham = _ham_segmentler(js)
    segs = segmentleri_bol(ham)
    SON_SUNUCU.bolme = (len(ham), len(segs))  # (Whisper segmenti, bölme sonrası) — iş adımında gösterilir
    return segs, str(js.get("language") or "").strip().lower()
