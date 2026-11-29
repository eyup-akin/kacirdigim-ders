"""Kaçırdığım Ders — FastAPI backend. Sözleşme: docs/SEMA.md."""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import analiz, depo, ilgi, isler, stt, tahta, vurgu

try:
    from . import arama  # başka ajan yazıyor
except Exception as _e:  # dosya yoksa ya da hatalıysa uygulama yine açılsın
    arama = None
    logging.getLogger("uvicorn.error").warning("arama modülü yüklenemedi: %s", _e)

log = logging.getLogger("uvicorn.error")
app = FastAPI(title="Kaçırdığım Ders")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

MAKS_SES = 300 * 1024 * 1024
MAKS_FOTO = 20 * 1024 * 1024
PARCA_SN = 300
GECICI_ONEK = "kd-ses-"


def _eski_gecicileri_sil() -> None:
    """Süreç öldürülürse (ör. --reload) finally çalışmaz: açılışta artık ses dizinlerini sil."""
    import glob

    for yol in glob.glob(os.path.join(tempfile.gettempdir(), GECICI_ONEK + "*")):
        shutil.rmtree(yol, ignore_errors=True)


_eski_gecicileri_sil()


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
    # dosya adı hafta-NN (iki hane); 90-99 test/demo haftaları için ayrılmıştır
    if not 1 <= hafta <= 99:
        raise HTTPException(400, "Hafta 1 ile 99 arasında olmalı")


def _analiz_uygula(ders: dict, hafta: int, h: dict, adimlar: list[str], ilerle=None) -> dict:
    """Haftanın tüm kayıtlarını analiz et → vurgu → indeksle (tahta dahil) → kaydet. tahta korunur."""
    def _il(x):
        if ilerle:
            ilerle(x)
    try:
        a = analiz.analiz_et(ders["ad"], hafta, h["kayitlar"], adim=adimlar.append)
        adimlar.append(f"Analiz tamamlandı ({a.get('model')}, {len(h['kayitlar'])} kayıt birleştirildi)")
    except analiz.AnalizHatasi as e:
        log.warning("Analiz hatası: %s", e)
        a = analiz.yedek_analiz(h["kayitlar"])
        adimlar.append(f"Analiz yapılamadı, ham metin kullanıldı: {e}")
    _il(0.85)
    if a.get("baslik"):
        h["baslik"] = a["baslik"]
    for alan in ("birlesik_metin", "ozet", "bolumler", "kavramlar", "sorular", "tamamlamalar"):
        h[alan] = a.get(alan, h.get(alan))
    h["vurgular"] = vurgu.vurgulari_hesapla(h["birlesik_metin"])
    adimlar.append(f"Vurgu skoru hesaplandı ({len(h['vurgular'])} vurgu)")
    _il(0.9)
    if arama is not None:
        try:
            arama.indeksle(ders["id"], hafta, h["baslik"], h["birlesik_metin"])
            if h.get("tahta"):
                arama.tahta_indeksle(ders["id"], hafta, h["baslik"], h["tahta"])
            adimlar.append("Arama indeksi güncellendi")
        except Exception as e:
            log.warning("İndeksleme hatası: %s", e)
            adimlar.append(f"İndeksleme başarısız: {e}")
    else:
        adimlar.append("Arama modülü yok, indeksleme atlandı")
    _il(0.95)
    # analiz sırasında eklenen tahta öğeleri ezilmesin
    guncel = depo.hafta_oku(ders["id"], hafta) or {}
    if guncel.get("tahta"):
        h["tahta"] = guncel["tahta"]
    depo.hafta_yaz(h)
    adimlar.append("Kaydedildi")
    return h


def _isle(ders: dict, hafta: int, kaynak: str, segmentler: list[dict], adimlar: list[str],
          dil: str | None = None, ilerle=None) -> dict:
    """kayitlar'a ekle → analiz → vurgu → indeksle → kaydet."""
    if not segmentler:
        raise HTTPException(422, "Kayıttan metin çıkmadı (ses boş ya da anlaşılmaz olabilir)")
    h = depo.kayit_ekle(ders["id"], hafta, kaynak, segmentler)
    if dil:
        h["kayitlar"][-1]["dil"] = dil
        h["dil"] = dil
    adimlar.append(f"Kayıt eklendi ({len(h['kayitlar'])}. kayıt, {len(segmentler)} segment)")
    return _analiz_uygula(ders, hafta, h, adimlar, ilerle)


def _sure(yol: str) -> float:
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", yol],
                           capture_output=True, text=True, timeout=30)
        return float(r.stdout.strip())
    except (subprocess.SubprocessError, ValueError, OSError):
        return float(PARCA_SN)


def _ses_isi(is_: isler.Is, ders: dict, hafta: int, kaynak: str, giris: str, gecici: str) -> dict:
    """Uzun sesi ~5 dk'lık 16 kHz mono wav parçalarına böl, sırayla yazıya dök, parça sesini hemen sil."""
    try:
        is_.durum("yazıya_dokuluyor", 0.02)
        parca_dir = os.path.join(gecici, "parcalar")
        os.makedirs(parca_dir)
        try:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", giris, "-ac", "1", "-ar", "16000",
                            "-c:a", "pcm_s16le", "-f", "segment", "-segment_time", str(PARCA_SN),
                            os.path.join(parca_dir, "parca-%03d.wav")], check=True, timeout=900)
        except subprocess.CalledProcessError as e:
            raise RuntimeError("Ses dosyası çözülemedi (desteklenmeyen ya da bozuk biçim)") from e
        os.remove(giris)  # özgün yükleme artık gerekmiyor
        parcalar = sorted(os.listdir(parca_dir))
        if not parcalar:
            raise RuntimeError("Ses dosyasından parça çıkmadı")
        n = len(parcalar)
        is_.adim(f"16 kHz mono wav'a çevrildi, {n} parçaya bölündü (~{PARCA_SN // 60} dk), özgün dosya silindi", 0.05)
        segmentler, diller, ofset = [], [], 0.0
        for i, ad in enumerate(parcalar, 1):
            yol = os.path.join(parca_dir, ad)
            try:
                sure = _sure(yol)
                with open(yol, "rb") as f:
                    veri = f.read()
                try:
                    segs, dil = stt.yaziya_dok_dil(veri, ad, "audio/wav")
                finally:
                    del veri
            finally:
                if os.path.exists(yol):
                    os.remove(yol)
            for sg in segs:
                segmentler.append({"bas": round(sg["bas"] + ofset, 2), "son": round(sg["son"] + ofset, 2),
                                   "metin": sg["metin"]})
            if dil:
                diller.append(dil)
            ofset += sure
            sunucu = getattr(stt.SON_SUNUCU, "ad", "Whisper")
            ham, son = getattr(stt.SON_SUNUCU, "bolme", (len(segs), len(segs)))
            bolme = f"; {ham} Whisper segmentinden uzunlar bölündü" if son != ham else ""
            is_.adim(f"Parça {i}/{n} yazıya döküldü ({sunucu}, {len(segs)} segment{bolme}), sesi silindi",
                     0.05 + 0.65 * i / n)
    finally:
        shutil.rmtree(gecici, ignore_errors=True)
        is_.ayarla(ses_silindi=not os.path.exists(gecici))
    dil = Counter(diller).most_common(1)[0][0] if diller else ""
    is_.adim(f"Tüm ses parçaları ve geçici dosyalar silindi (toplam {ofset / 60:.1f} dk"
             + (f", dil: {dil})" if dil else ")"))
    is_.durum("analiz", 0.7)
    ilgi.kontrol_et(ders, hafta, segmentler, lambda m: is_.adim(m, 0.72))  # ilgisizse iş "hata" ile biter, kayıt yazılmaz
    return _isle(ders, hafta, kaynak, segmentler, is_.adimlar, dil=dil or None, ilerle=is_.ilerle)


def _foto_isi(is_: isler.Is, ders: dict, hafta: int, kaynak: str, veri: bytes, mime: str) -> dict:
    is_.durum("analiz", 0.1)
    jpg = tahta.jpg_yap(veri, mime)
    mevcut = depo.hafta_oku(ders["id"], hafta) or {}
    bm = mevcut.get("birlesik_metin") or []
    is_.adim("Tahta okunuyor" + (f" ({len(bm)} segmentlik ders metniyle eşleştirilecek)" if bm else " (hafta metni yok)"), 0.2)

    def uret(tid: str) -> dict:
        sonuc = tahta.oku(jpg, ders["ad"], hafta, bm, adim=is_.adimlar.append)
        klasor = depo.medya_klasoru(ders["id"], hafta)
        klasor.mkdir(parents=True, exist_ok=True)
        (klasor / f"{tid}.jpg").write_bytes(jpg)
        model = sonuc.pop("model", "")
        is_.adim(f"Tahta okundu ({model}): {sonuc['baslik']}", 0.8)
        return {"dosya": f"/medya/{ders['id']}/hafta-{hafta:02d}/{tid}.jpg", **sonuc}

    h = depo.tahta_ekle(ders["id"], hafta, kaynak, uret)
    if arama is not None:
        try:
            arama.tahta_indeksle(ders["id"], hafta, h.get("baslik", ""), h.get("tahta", []))
            is_.adim("Tahta metni arama indeksine eklendi", 0.95)
        except Exception as e:
            log.warning("Tahta indeksleme hatası: %s", e)
            is_.adim(f"Tahta indekslenemedi: {e}")
    is_.adim("Kaydedildi")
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
    """Sesi geçici dizine yazar ve iş kuyruğuna atar; hemen {is_id, durum} döner."""
    d = _ders_veya_404(ders_id)
    _hafta_dogrula(hafta)
    gecici = tempfile.mkdtemp(prefix=GECICI_ONEK)
    teslim = False
    try:
        uzanti = os.path.splitext(ses.filename or "")[1].lower()[:8] or ".bin"
        giris = os.path.join(gecici, "giris" + uzanti)
        boyut = 0
        with open(giris, "wb") as f:
            while parca := await ses.read(1024 * 1024):
                boyut += len(parca)
                if boyut > MAKS_SES:
                    raise HTTPException(413, "Ses dosyası çok büyük (en fazla 300 MB)")
                f.write(parca)
        if boyut == 0:
            raise HTTPException(400, "Boş ses dosyası geldi")
        boyut_metin = f"{boyut / 1048576:.1f} MB" if boyut >= 1048576 else f"{boyut // 1024} KB"
        is_ = isler.gonder("kayit", ders_id, hafta,
                           lambda j: _ses_isi(j, d, hafta, kaynak, giris, gecici),
                           [f"Ses alındı ({boyut_metin}, geçici)"])
        teslim = True
        return {"is_id": is_["is_id"], "durum": is_["durum"]}
    finally:
        await ses.close()
        if not teslim:
            shutil.rmtree(gecici, ignore_errors=True)


@app.post("/api/dersler/{ders_id}/haftalar/{hafta}/foto")
async def foto_yukle(ders_id: str, hafta: int, foto: UploadFile = File(...), kaynak: str = Form("")):
    d = _ders_veya_404(ders_id)
    _hafta_dogrula(hafta)
    try:
        veri = await foto.read()
    finally:
        await foto.close()
    if not veri:
        raise HTTPException(400, "Boş fotoğraf geldi")
    if len(veri) > MAKS_FOTO:
        raise HTTPException(413, "Fotoğraf çok büyük (en fazla 20 MB)")
    mime = foto.content_type or "image/jpeg"
    is_ = isler.gonder("foto", ders_id, hafta, lambda j: _foto_isi(j, d, hafta, kaynak, veri, mime),
                       [f"Fotoğraf alındı ({len(veri) // 1024} KB)"])
    return {"is_id": is_["is_id"], "durum": is_["durum"]}


@app.post("/api/dersler/{ders_id}/haftalar/{hafta}/yeniden-analiz")
async def yeniden_analiz(ders_id: str, hafta: int):
    """Haftanın mevcut kayıtlarını (silmeden) yeniden analiz eder; tahta korunur. İş kuyruğu ile."""
    d = _ders_veya_404(ders_id)
    _hafta_dogrula(hafta)
    h = depo.hafta_oku(ders_id, hafta)
    if not h or not h.get("kayitlar"):
        raise HTTPException(404, f"{hafta}. hafta için yeniden analiz edilecek kayıt yok")

    def is_fonk(j: isler.Is) -> dict:
        j.durum("analiz", 0.7)
        guncel = depo.hafta_oku(ders_id, hafta) or h
        return _analiz_uygula(d, hafta, guncel, j.adimlar, j.ilerle)

    is_ = isler.gonder("yeniden_analiz", ders_id, hafta, is_fonk,
                       [f"Yeniden analiz istendi ({len(h['kayitlar'])} kayıt)"])
    return {"is_id": is_["is_id"], "durum": is_["durum"]}


@app.delete("/api/dersler/{ders_id}/haftalar/{hafta}")
async def hafta_sil(ders_id: str, hafta: int):
    _ders_veya_404(ders_id)
    _hafta_dogrula(hafta)
    sonuc = depo.hafta_sil(ders_id, hafta)
    parca = 0
    if arama is not None:
        parca = await run_in_threadpool(arama.hafta_sil, ders_id, hafta)
    if not sonuc["hafta_dosyasi"] and not sonuc["medya"] and not parca:
        raise HTTPException(404, f"{hafta}. hafta için silinecek veri yok")
    return {"silindi": True, **sonuc, "indeks_parcasi": parca}


@app.get("/api/isler")
def is_listesi():
    return isler.liste()


@app.get("/api/isler/{is_id}")
def is_durumu(is_id: str):
    j = isler.getir(is_id)
    if not j:
        raise HTTPException(404, "İş bulunamadı (yalnız son 100 iş saklanır)")
    return j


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


depo.MEDYA_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/medya", StaticFiles(directory=depo.MEDYA_DIR, check_dir=False), name="medya")

_FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
if _FRONTEND.is_dir():
    app.mount("/", StaticFiles(directory=_FRONTEND, html=True, check_dir=False), name="frontend")
