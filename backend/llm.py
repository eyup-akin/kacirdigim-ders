"""Ortak LLM sağlayıcı katmanı: .env LLM_ZINCIRI sırasıyla dener (NVIDIA → Gemini).

LLM_ZINCIRI=nvidia:<model>,gemini:<model>,...  (boşsa GEMINI_MODEL + GEMINI_YEDEK_MODELLER)
NVIDIA_API_KEY yoksa nvidia adımları atlanır. İlk hatada sıradaki sağlayıcıya geçilir.
Kota (429) veren model bir süre atlanır. Embedding bu katmanda değil (arama.py, Gemini).
"""
from __future__ import annotations

import base64
import json
import logging
import os
import re
import threading
import time

import httpx
from dotenv import load_dotenv

log = logging.getLogger("uvicorn.error")
NVIDIA_URL = "https://integrate.api.nvidia.com/v1"
ZAMAN_ASIMI = 90
KOTA_BEKLE = 15 * 60  # 429 veren modeli bu kadar saniye atla
_kota: dict[str, float] = {}
_nv_modeller: list[str] | None = None
_kilit = threading.Lock()


class LLMHatasi(RuntimeError):
    pass


def _env(ad: str) -> str:
    load_dotenv(override=True)
    return (os.getenv(ad) or "").strip()


def zincir() -> list[tuple[str, str]]:
    ham = _env("LLM_ZINCIRI")
    if not ham:
        ilk = _env("GEMINI_MODEL") or "gemini-3.6-flash"
        yed = [m.strip() for m in _env("GEMINI_YEDEK_MODELLER").split(",") if m.strip()]
        ham = ",".join(f"gemini:{m}" for m in dict.fromkeys([ilk] + yed))
    sonuc = []
    for p in ham.split(","):
        p = p.strip()
        if not p:
            continue
        saglayici, _, model = p.partition(":")
        if not model:
            saglayici, model = "gemini", saglayici
        sonuc.append((saglayici.strip().lower(), model.strip()))
    return sonuc


def anahtar_var() -> bool:
    return bool(_env("NVIDIA_API_KEY") or _env("GEMINI_API_KEY"))


def _temizle(metin: str) -> str:
    metin = re.sub(r"<think>.*?</think>", "", metin or "", flags=re.S | re.I)
    metin = re.sub(r"^.*?</think>", "", metin, flags=re.S | re.I)  # açılışsız kapanış
    return metin.strip()


def json_coz(metin: str):
    metin = _temizle(metin)
    m = re.search(r"```(?:json)?\s*(.*?)```", metin, re.S)
    if m:
        metin = m.group(1).strip()
    try:
        return json.loads(metin)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", metin, re.S)
        if m:
            return json.loads(m.group(0))
        raise


def _nv_model_coz(model: str, anahtar: str) -> str:
    """Model adı listede yoksa en yakın adı seç (ör. super → super-vl)."""
    global _nv_modeller
    if _nv_modeller is None:
        try:
            r = httpx.get(f"{NVIDIA_URL}/models", headers={"Authorization": f"Bearer {anahtar}"}, timeout=20)
            _nv_modeller = [m["id"] for m in r.json().get("data", [])]
        except Exception:
            return model
    if not _nv_modeller or model in _nv_modeller:
        return model
    kok = model.split("/")[-1].split("-")
    adaylar = [m for m in _nv_modeller if all(k in m for k in kok[:3])]
    vl = [m for m in adaylar if "vl" in m]
    return (vl or adaylar or [model])[0]


def _gorsel_destekli(saglayici: str, model: str) -> bool:
    return saglayici == "gemini" or any(x in model for x in ("vl", "omni", "vision"))


def _nvidia(model: str, sistem: str, istem: str, gorsel: bytes | None, json_mod: bool) -> str:
    anahtar = _env("NVIDIA_API_KEY")
    model = _nv_model_coz(model, anahtar)
    icerik = istem
    if gorsel is not None:
        b64 = base64.b64encode(gorsel).decode()
        icerik = [{"type": "text", "text": istem},
                  {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}]
    govde = {"model": model, "temperature": 0.2, "max_tokens": 16384,
             "messages": [{"role": "system", "content": sistem + ("\nYalnız geçerli JSON döndür." if json_mod else "")},
                          {"role": "user", "content": icerik}]}
    if json_mod:
        govde["response_format"] = {"type": "json_object"}
    baslik = {"Authorization": f"Bearer {anahtar}", "Accept": "application/json"}
    r = httpx.post(f"{NVIDIA_URL}/chat/completions", json=govde, headers=baslik, timeout=ZAMAN_ASIMI)
    if r.status_code in (400, 422) and json_mod:  # response_format desteklenmiyorsa promptla iste
        govde.pop("response_format", None)
        r = httpx.post(f"{NVIDIA_URL}/chat/completions", json=govde, headers=baslik, timeout=ZAMAN_ASIMI)
    if r.status_code >= 400:
        raise LLMHatasi(f"{r.status_code} {r.text[:200]}")
    msg = r.json()["choices"][0]["message"]
    return msg.get("content") or ""


def _gemini(model: str, sistem: str, istem: str, gorsel: bytes | None, json_mod: bool) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=_env("GEMINI_API_KEY"),
                          http_options=types.HttpOptions(timeout=ZAMAN_ASIMI * 1000,
                                                         retry_options=types.HttpRetryOptions(attempts=1)))
    icerik = [types.Part.from_bytes(data=gorsel, mime_type="image/jpeg"), istem] if gorsel is not None else istem
    cfg = {"system_instruction": sistem, "temperature": 0.2}
    if json_mod:
        cfg["response_mime_type"] = "application/json"
    r = client.models.generate_content(model=model, contents=icerik, config=types.GenerateContentConfig(**cfg))
    return r.text or ""


def uret(sistem: str, istem: str, *, json_mod: bool = False, gorsel: bytes | None = None,
         adim=None) -> tuple[object, str]:
    """Zinciri sırayla dener. Dönüş: (metin ya da JSON nesnesi, "saglayici:model").

    adim: isteğe bağlı callable(str) — her deneme/başarı Türkçe olarak bildirilir.
    """
    hatalar = []
    anahtarlar = {"nvidia": _env("NVIDIA_API_KEY"), "gemini": _env("GEMINI_API_KEY")}
    for saglayici, model in zincir():
        etiket = f"{saglayici}:{model}"
        if saglayici not in anahtarlar or not anahtarlar[saglayici]:
            continue
        if gorsel is not None and not _gorsel_destekli(saglayici, model):
            continue
        with _kilit:
            if _kota.get(etiket, 0) > time.time():
                continue
        try:
            fonk = _nvidia if saglayici == "nvidia" else _gemini
            metin = fonk(model, sistem, istem, gorsel, json_mod)
            sonuc = json_coz(metin) if json_mod else _temizle(metin)
            if not sonuc:
                raise LLMHatasi("boş yanıt")
            if adim:
                adim(f"Yanıt veren model: {etiket}")
            return sonuc, etiket
        except Exception as e:
            kisa = str(e)[:160]
            if "429" in kisa or "RESOURCE_EXHAUSTED" in kisa:
                with _kilit:
                    _kota[etiket] = time.time() + KOTA_BEKLE
            hatalar.append(f"{etiket}: {kisa}")
            log.warning("LLM %s başarısız: %s", etiket, kisa)
            if adim:
                adim(f"{etiket} yanıt vermedi, sıradaki modele geçiliyor")
    raise LLMHatasi("Hiçbir model yanıt vermedi: " + (" | ".join(hatalar) or "anahtar tanımlı değil"))
