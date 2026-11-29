"""İş kuyruğu: tek işçi (Whisper sunucusu tek, işler sırayla), kayıtlar data/isler.json'da kalıcı.

- Her durum değişikliğinde son EN_COK iş atomik olarak data/isler.json'a yazılır.
- `hafta` alanı dosyaya (ve belleğe) yazılmaz; `getir()` tamam durumunda haftayı depodan okur.
- Açılışta dosya okunur; tamam/hata olmayan işler (yarıda kalanlar) "hata" olarak işaretlenir.
  Kuyruk kendisi kalıcı değildir: yarım kalan iş yeniden çalıştırılmaz (ses zaten silinmiştir).
"""
from __future__ import annotations

import json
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
_kilit = threading.RLock()
EN_COK = 100
IS_DOSYASI = depo.DATA / "isler.json"
_sayac = 0

YARIM_MESAJI = {
    "kayit": "Sunucu yeniden başladı, iş yarım kaldı; lütfen kaydı tekrar yükleyin. Ses zaten silinmişti.",
    "foto": "Sunucu yeniden başladı, iş yarım kaldı; lütfen fotoğrafı tekrar yükleyin.",
    "yeniden_analiz": "Sunucu yeniden başladı, iş yarım kaldı; lütfen yeniden analizi tekrar başlatın.",
}
_BITTI = ("tamam", "hata")


def _kaydet() -> None:
    """_kilit altında çağrılır: son EN_COK işi (hafta ve iç alanlar hariç) atomik yazar."""
    kayitlar = sorted(_isler.values(), key=lambda k: k["_sira"])[-EN_COK:]
    veri = [{**{a: v for a, v in k.items() if not a.startswith("_") and a != "hafta"}, "sira": k["_sira"]}
            for k in kayitlar]
    try:
        depo._yaz_json(IS_DOSYASI, veri)
    except OSError as e:  # iş kaydı yazılamasa da iş sürsün
        log.warning("İş kaydı yazılamadı (%s): %s", IS_DOSYASI, e)


def _yukle() -> None:
    """Açılışta data/isler.json'u okur; yarım kalan işleri hata olarak kapatır."""
    global _sayac
    try:
        veri = json.loads(IS_DOSYASI.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return
    except (OSError, json.JSONDecodeError) as e:
        log.warning("İş kaydı okunamadı (%s), boş başlanıyor: %s", IS_DOSYASI, e)
        return
    degisti = False
    with _kilit:
        for i, k in enumerate(veri if isinstance(veri, list) else [], 1):
            if not isinstance(k, dict) or not k.get("is_id"):
                continue
            k["_sira"] = int(k.pop("sira", i) or i)
            k.setdefault("adimlar", [])
            if k.get("durum") not in _BITTI:
                mesaj = YARIM_MESAJI.get(k.get("tur"), YARIM_MESAJI["kayit"])
                k["adimlar"].append(f"Hata: {mesaj}")
                k.update(durum="hata", hata=mesaj)
                if k.get("tur") == "kayit":
                    k["ses_silindi"] = True  # açılışta app.py artık geçici ses dizinlerini siler
                degisti = True
            _isler[k["is_id"]] = k
            _sayac = max(_sayac, k["_sira"])
        if degisti:
            _kaydet()


class Is:
    """Çalışan işin durumunu güncellemek için küçük sarmalayıcı. Her güncelleme diske yansır."""

    def __init__(self, kayit: dict):
        self.kayit = kayit

    @property
    def adimlar(self) -> "_Adimlar":
        return _Adimlar(self.kayit["adimlar"])

    def adim(self, metin: str, ilerleme: float | None = None) -> None:
        with _kilit:
            self.kayit["adimlar"].append(metin)
            if ilerleme is not None:
                self.kayit["ilerleme"] = round(max(self.kayit["ilerleme"], min(1.0, ilerleme)), 3)
            _kaydet()

    def durum(self, durum: str, ilerleme: float | None = None) -> None:
        with _kilit:
            self.kayit["durum"] = durum
            if ilerleme is not None:
                self.kayit["ilerleme"] = round(max(self.kayit["ilerleme"], min(1.0, ilerleme)), 3)
            _kaydet()

    def ilerle(self, ilerleme: float) -> None:
        self.durum(self.kayit["durum"], ilerleme)

    def ayarla(self, **alanlar) -> None:
        with _kilit:
            self.kayit.update(alanlar)
            _kaydet()


class _Adimlar:
    """`is_.adimlar.append(...)` kullanan kod da diske yazsın diye ince liste görünümü."""

    def __init__(self, hedef: list):
        self._hedef = hedef

    def append(self, metin) -> None:  # type: ignore[override]
        with _kilit:
            self._hedef.append(metin)
            _kaydet()

    def __iter__(self):
        return iter(list(self._hedef))

    def __len__(self) -> int:
        return len(self._hedef)

    def __getitem__(self, i):
        return self._hedef[i]


def _calistir(is_: Is, fonk: Callable[[Is], dict]) -> None:
    try:
        fonk(is_)  # dönen hafta saklanmaz; getir() depodan okur
        is_.ayarla(durum="tamam", ilerleme=1.0)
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
        "ses_silindi": tur != "kayit", "hata": None, "olusturma": depo.simdi(),
    }
    global _sayac
    with _kilit:
        _sayac += 1
        kayit["_sira"] = _sayac
        _isler[is_id] = kayit
        if len(_isler) > EN_COK:
            for eski in sorted(_isler, key=lambda k: _isler[k]["_sira"])[: len(_isler) - EN_COK]:
                if _isler[eski]["durum"] in _BITTI:
                    _isler.pop(eski, None)
        _kaydet()
    _havuz.submit(_calistir, Is(kayit), fonk)
    return getir(is_id, hafta_ekle=False)


def getir(is_id: str, hafta_ekle: bool = True) -> dict | None:
    """İş kopyası. tamam durumunda `hafta` güncel hafta JSON'u (depodan), değilse null."""
    with _kilit:
        k = _isler.get(is_id)
        if not k:
            return None
        sonuc = {a: (list(v) if isinstance(v, list) else v) for a, v in k.items() if not a.startswith("_")}
    sonuc["hafta"] = None
    if hafta_ekle and sonuc.get("durum") == "tamam":
        try:
            sonuc["hafta"] = depo.hafta_oku(sonuc["ders_id"], sonuc["hafta_no"])
        except (OSError, ValueError, json.JSONDecodeError) as e:
            log.warning("İş %s: hafta okunamadı: %s", is_id, e)
    return sonuc


def liste() -> list[dict]:
    with _kilit:
        kimlikler = sorted(_isler, key=lambda k: _isler[k]["_sira"], reverse=True)
    sonuc = []
    for k in kimlikler:
        g = getir(k, hafta_ekle=False)
        if g:
            g.pop("hafta", None)  # listede tam hafta JSON'u taşınmaz
            sonuc.append(g)
    return sonuc


_yukle()
