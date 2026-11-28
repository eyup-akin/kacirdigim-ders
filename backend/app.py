"""Kaçırdığım Ders — FastAPI backend. Sözleşme: docs/SEMA.md."""
from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import analiz, depo, stt, vurgu

try:
    from . import arama  # başka ajan yazıyor
except Exception as _e:  # dosya yoksa ya da hatalıysa uygulama yine açılsın
    arama = None
    logging.getLogger("uvicorn.error").warning("arama modülü yüklenemedi: %s", _e)

log = logging.getLogger("uvicorn.error")
app = FastAPI(title="Kaçırdığım Ders")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

MAKS_SES = 200 * 1024 * 1024


class Segment(BaseModel):
    bas: float = 0.0
    son: float = 0.0
    metin: str


class MetinGirdi(BaseModel):
    kaynak: str = ""
    segmentler: list[Segment] = Field(default_factory=list)


def _ders_veya_404(ders_id: str) -> dict:
    d = depo.ders(ders_id)
    if not d:
        raise HTTPException(404, f"'{ders_id}' adlı ders bulunamadı")
    return d


def _hafta_dogrula(hafta: int) -> None:
    if not 1 <= hafta <= 52:
        raise HTTPException(400, "Hafta 1 ile 52 arasında olmalı")


def _isle(ders: dict, hafta: int, kaynak: str, segmentler: list[dict], adimlar: list[str]) -> dict:
    """kayitlar'a ekle → analiz → vurgu → indeksle → kaydet."""
    if not segmentler:
        raise HTTPException(422, "Kayıttan metin çıkmadı (ses boş ya da anlaşılmaz olabilir)")
    h = depo.kayit_ekle(ders["id"], hafta, kaynak, segmentler)
    adimlar.append(f"Kayıt eklendi ({len(h['kayitlar'])}. kayıt, {len(segmentler)} segment)")
    try:
        a = analiz.analiz_et(ders["ad"], hafta, h["kayitlar"])
        adimlar.append(f"Gemini analizi tamamlandı ({a.get('model')}, {len(h['kayitlar'])} kayıt birleştirildi)")
    except analiz.AnalizHatasi as e:
        log.warning("Analiz hatası: %s", e)
        a = analiz.yedek_analiz(h["kayitlar"])
        adimlar.append(f"Analiz yapılamadı, ham metin kullanıldı: {e}")
    if a.get("baslik"):
        h["baslik"] = a["baslik"]
    for alan in ("birlesik_metin", "ozet", "bolumler", "kavramlar", "sorular", "tamamlamalar"):
        h[alan] = a.get(alan, h.get(alan))
    h["vurgular"] = vurgu.vurgulari_hesapla(h["birlesik_metin"])
    adimlar.append(f"Vurgu skoru hesaplandı ({len(h['vurgular'])} vurgu)")
    if arama is not None:
        try:
            arama.indeksle(ders["id"], hafta, h["baslik"], h["birlesik_metin"])
            adimlar.append("Arama indeksi güncellendi")
        except Exception as e:
            log.warning("İndeksleme hatası: %s", e)
            adimlar.append(f"İndeksleme başarısız: {e}")
    else:
        adimlar.append("Arama modülü yok, indeksleme atlandı")
    depo.hafta_yaz(h)
    adimlar.append("Kaydedildi")
    return h


@app.get("/api/dersler")
def dersler():
    return [{**d, "hafta_sayisi": len(depo.haftalar(d["id"]))} for d in depo.dersler()]


@app.get("/api/dersler/{ders_id}")
def ders_detay(ders_id: str):
    d = _ders_veya_404(ders_id)
    return {**d, "haftalar": [
        {"hafta": h["hafta"], "baslik": h.get("baslik", ""), "ozet": h.get("ozet", ""),
         "kayit_sayisi": len(h.get("kayitlar", []))}
        for h in depo.haftalar(ders_id)
    ]}


@app.get("/api/dersler/{ders_id}/haftalar/{hafta}")
def hafta_detay(ders_id: str, hafta: int):
    _ders_veya_404(ders_id)
    _hafta_dogrula(hafta)
    h = depo.hafta_oku(ders_id, hafta)
    if not h:
        raise HTTPException(404, f"{hafta}. hafta için henüz kayıt yok")
    return h


@app.post("/api/dersler/{ders_id}/haftalar/{hafta}/kayit")
async def kayit_yukle(ders_id: str, hafta: int, ses: UploadFile = File(...), kaynak: str = Form("")):
    d = _ders_veya_404(ders_id)
    _hafta_dogrula(hafta)
    adimlar: list[str] = []
    veri = b""
    try:
        veri = await ses.read()
        if len(veri) > MAKS_SES:
            raise HTTPException(413, "Ses dosyası çok büyük (en fazla 200 MB)")
        adimlar.append(f"Ses alındı ({len(veri) // 1024} KB, yalnız bellekte)")
        try:
            segmentler = await run_in_threadpool(stt.yaziya_dok, veri, ses.filename or "ses.webm",
                                                 ses.content_type or "application/octet-stream")
        except stt.STTHatasi as e:
            raise HTTPException(502, str(e)) from e
        adimlar.append(f"Whisper metne çevirdi ({len(segmentler)} segment)")
    finally:
        # KVKK: ses verisi hemen bırakılır, geçici dosyalar kapanır/silinir
        veri = b""
        await ses.close()
    adimlar.append("Ses silindi")
    h = await run_in_threadpool(_isle, d, hafta, kaynak, segmentler, adimlar)
    return {"ses_silindi": True, "adimlar": adimlar, "hafta": h}


@app.post("/api/dersler/{ders_id}/haftalar/{hafta}/metin")
async def metin_ekle(ders_id: str, hafta: int, girdi: MetinGirdi):
    d = _ders_veya_404(ders_id)
    _hafta_dogrula(hafta)
    segs = [s.model_dump() for s in girdi.segmentler if s.metin.strip()]
    adimlar = ["Metin alındı (STT atlandı)"]
    h = await run_in_threadpool(_isle, d, hafta, girdi.kaynak, segs, adimlar)
    return {"ses_silindi": True, "adimlar": adimlar, "hafta": h}


@app.get("/api/ara")
async def ara(q: str = Query(..., min_length=1), ders_id: str | None = None):
    if arama is None:
        raise HTTPException(503, "Arama modülü henüz hazır değil")
    try:
        return await run_in_threadpool(arama.ara, q, ders_id or None)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Arama başarısız: {e}") from e


_FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
if _FRONTEND.is_dir():
    app.mount("/", StaticFiles(directory=_FRONTEND, html=True, check_dir=False), name="frontend")
