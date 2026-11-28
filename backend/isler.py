"""Bellek içi iş kuyruğu: tek işçi (Whisper sunucusu tek, işler sırayla).

Not: işler yalnız bellekte tutulur; uygulama yeniden başlarsa (ör. --reload) bekleyen ve
biten işlerin kaydı kaybolur. Hackathon kapsamında kabul edildi.
"""
from __future__ import annotations

import logging
import threading
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

from . import depo

log = logging.getLogger("uvicorn.error")
_havuz = ThreadPoolExecutor(max_workers=1, thread_name_prefix="is")
_isler: dict[str, dict] = {}
_kilit = threading.Lock()
EN_COK = 50
_sayac = 0


class Is:
    """Çalışan işin durumunu güncellemek için küçük sarmalayıcı."""

    def __init__(self, kayit: dict):
        self.kayit = kayit

    @property
    def adimlar(self) -> list[str]:
        return self.kayit["adimlar"]

    def adim(self, metin: str, ilerleme: float | None = None) -> None:
        with _kilit:
            self.kayit["adimlar"].append(metin)
            if ilerleme is not None:
                self.kayit["ilerleme"] = round(max(self.kayit["ilerleme"], min(1.0, ilerleme)), 3)

    def durum(self, durum: str, ilerleme: float | None = None) -> None:
        with _kilit:
            self.kayit["durum"] = durum
            if ilerleme is not None:
                self.kayit["ilerleme"] = round(max(self.kayit["ilerleme"], min(1.0, ilerleme)), 3)

    def ilerle(self, ilerleme: float) -> None:
        self.durum(self.kayit["durum"], ilerleme)

    def ayarla(self, **alanlar) -> None:
        with _kilit:
            self.kayit.update(alanlar)


def _calistir(is_: Is, fonk: Callable[[Is], dict]) -> None:
    try:
        hafta = fonk(is_)
        is_.ayarla(durum="tamam", ilerleme=1.0, hafta=hafta)
    except Exception as e:
        detay = getattr(e, "detail", None) or str(e) or e.__class__.__name__
        log.warning("İş %s başarısız: %s\n%s", is_.kayit["is_id"], detay, traceback.format_exc())
        is_.adim(f"Hata: {detay}")
        is_.ayarla(durum="hata", hata=str(detay))
    finally:
        temizle = is_.kayit.pop("_temizle", None)
        if temizle:
            try:
                temizle()
            except Exception:
                pass


def gonder(tur: str, ders_id: str, hafta: int, fonk: Callable[[Is], dict], ilk_adimlar: list[str] | None = None) -> dict:
    """Yeni iş oluşturur ve kuyruğa atar; iş durumunun kopyasını döndürür."""
    is_id = uuid.uuid4().hex[:8]
    kayit = {
        "is_id": is_id, "tur": tur, "ders_id": ders_id, "hafta_no": int(hafta),
        "durum": "kuyrukta", "ilerleme": 0.0, "adimlar": list(ilk_adimlar or []),
        "ses_silindi": tur != "kayit", "hata": None, "hafta": None, "olusturma": depo.simdi(),
    }
    global _sayac
    with _kilit:
        _sayac += 1
        kayit["_sira"] = _sayac
        _isler[is_id] = kayit
        if len(_isler) > EN_COK:
            for eski in sorted(_isler, key=lambda k: _isler[k]["_sira"])[: len(_isler) - EN_COK]:
                if _isler[eski]["durum"] in ("tamam", "hata"):
                    _isler.pop(eski, None)
    _havuz.submit(_calistir, Is(kayit), fonk)
    return getir(is_id)


def getir(is_id: str) -> dict | None:
    with _kilit:
        k = _isler.get(is_id)
        if not k:
            return None
        return {a: (list(v) if isinstance(v, list) else v) for a, v in k.items() if not a.startswith("_")}


def liste() -> list[dict]:
    with _kilit:
        kimlikler = sorted(_isler, key=lambda k: _isler[k]["_sira"], reverse=True)
    sonuc = []
    for k in kimlikler:
        g = getir(k)
        if g:
            g.pop("hafta", None)  # listede tam hafta JSON'u taşınmaz
            sonuc.append(g)
    return sonuc
