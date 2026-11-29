"""Veri deposu: data/dersler.json ve data/dersler/<ders_id>/hafta-NN.json."""
from __future__ import annotations

import json
import os
import re
import tempfile
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
DATA = KOK / "data"
DERSLER_JSON = DATA / "dersler.json"
DERSLER_DIR = DATA / "dersler"
MEDYA_DIR = DATA / "medya"
TR = timezone(timedelta(hours=3))
_kilit = threading.RLock()

VARSAYILAN_DERSLER = [
    {"id": "isletim-sistemleri", "ad": "İşletim Sistemleri", "hoca": "Dr. Öğr. Üyesi A. Yılmaz", "renk": "#f97316"},
    {"id": "veritabani", "ad": "Veritabanı Yönetim Sistemleri", "hoca": "Doç. Dr. M. Kaya", "renk": "#3b82f6"},
    {"id": "algoritmalar", "ad": "Algoritmalar", "hoca": "Prof. Dr. S. Demir", "renk": "#22c55e"},
]


def simdi() -> str:
    return datetime.now(TR).isoformat(timespec="seconds")


def _yaz_json(yol: Path, veri) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    fd, gecici = tempfile.mkstemp(dir=yol.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False, indent=2)
        os.replace(gecici, yol)
    finally:
        if os.path.exists(gecici):
            os.remove(gecici)


def _gecerli_id(ders_id: str) -> bool:
    return bool(re.fullmatch(r"[a-z0-9][a-z0-9\-]{0,63}", ders_id or ""))


def dersler() -> list[dict]:
    with _kilit:
        if not DERSLER_JSON.exists():
            _yaz_json(DERSLER_JSON, VARSAYILAN_DERSLER)
        return json.loads(DERSLER_JSON.read_text(encoding="utf-8"))


def ders(ders_id: str) -> dict | None:
    return next((d for d in dersler() if d.get("id") == ders_id), None)


def _hafta_yolu(ders_id: str, hafta: int) -> Path:
    if not _gecerli_id(ders_id):
        raise ValueError("Geçersiz ders kimliği")
    return DERSLER_DIR / ders_id / f"hafta-{int(hafta):02d}.json"


def haftalar(ders_id: str) -> list[dict]:
    if not _gecerli_id(ders_id):
        return []
    klasor = DERSLER_DIR / ders_id
    if not klasor.is_dir():
        return []
    sonuc = []
    for p in sorted(klasor.glob("hafta-*.json")):
        try:
            sonuc.append(json.loads(p.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return sorted(sonuc, key=lambda h: h.get("hafta", 0))


def hafta_oku(ders_id: str, hafta: int) -> dict | None:
    yol = _hafta_yolu(ders_id, hafta)
    if not yol.exists():
        return None
    return json.loads(yol.read_text(encoding="utf-8"))


def bos_hafta(ders_id: str, hafta: int) -> dict:
    return {
        "ders_id": ders_id, "hafta": int(hafta), "baslik": f"Hafta {int(hafta)}",
        "kayitlar": [], "birlesik_metin": [], "ozet": "", "bolumler": [], "kavramlar": [],
        "vurgular": [], "sorular": [], "tamamlamalar": [], "guncellendi": simdi(),
    }


def hafta_yaz(veri: dict, tahta_eslestir: bool = True) -> None:
    """Hafta dosyasını atomik yazar. tahta_eslestir: tahta öğelerinin ilgili_segment_no'su
    güncel birleşik metne göre (TF-IDF, LLM'siz) yeniden hesaplanır."""
    if tahta_eslestir and veri.get("tahta"):
        from . import tahta  # döngüsel içe aktarmayı önlemek için geç

        tahta.hafta_tahtalarini_eslestir(veri)
    with _kilit:
        veri["guncellendi"] = simdi()
        _yaz_json(_hafta_yolu(veri["ders_id"], veri["hafta"]), veri)


def kayit_ekle(ders_id: str, hafta: int, kaynak: str, segmentler: list[dict]) -> dict:
    """Ham kaydı hafta dosyasına ekler, güncel hafta sözlüğünü döndürür."""
    with _kilit:
        h = hafta_oku(ders_id, hafta) or bos_hafta(ders_id, hafta)
        mevcut = {k.get("id") for k in h["kayitlar"]}
        i = len(h["kayitlar"]) + 1
        while f"k{i}" in mevcut:
            i += 1
        sure = max((float(s.get("son", 0)) for s in segmentler), default=0.0)
        h["kayitlar"].append({
            "id": f"k{i}", "kaynak": kaynak or f"Öğrenci {i}", "eklenme": simdi(),
            "sure_sn": round(sure, 1), "segmentler": segmentler,
        })
        hafta_yaz(h)
        return h


def medya_klasoru(ders_id: str, hafta: int) -> Path:
    if not _gecerli_id(ders_id):
        raise ValueError("Geçersiz ders kimliği")
    return MEDYA_DIR / ders_id / f"hafta-{int(hafta):02d}"


def tahta_ekle(ders_id: str, hafta: int, kaynak: str, uret) -> dict:
    """Kilit altında yeni tahta id'si ayırır; uret(tid) -> öğe sözlüğü (dosya, baslik, ...) döner.

    Hafta yoksa boş hafta oluşturulur. Güncel hafta sözlüğünü döndürür.
    """
    with _kilit:
        h = hafta_oku(ders_id, hafta) or bos_hafta(ders_id, hafta)
        h.setdefault("tahta", [])
        mevcut = {t.get("id") for t in h["tahta"]}
        i = len(h["tahta"]) + 1
        while f"t{i}" in mevcut:
            i += 1
        tid = f"t{i}"
    oge = uret(tid)  # uzun Gemini çağrısı kilit dışında (tek işçi olduğu için id çakışmaz)
    with _kilit:
        h = hafta_oku(ders_id, hafta) or bos_hafta(ders_id, hafta)
        h.setdefault("tahta", [])
        h["tahta"].append({"id": tid, "kaynak": kaynak or "Öğrenci", "eklenme": simdi(), **oge})
        hafta_yaz(h, tahta_eslestir=False)  # metin değişmedi; görsel modelin seçimi korunur
        return h


def hafta_sil(ders_id: str, hafta: int) -> dict:
    """Hafta dosyasını ve medya klasörünü siler."""
    import shutil

    with _kilit:
        yol = _hafta_yolu(ders_id, hafta)
        dosya = yol.exists()
        if dosya:
            yol.unlink()
        medya = medya_klasoru(ders_id, hafta)
        medya_var = medya.is_dir()
        if medya_var:
            shutil.rmtree(medya)
        return {"hafta_dosyasi": dosya, "medya": medya_var}
