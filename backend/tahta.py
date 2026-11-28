"""Tahta fotoğrafı: Gemini görsel modeliyle tahtadaki yazı/formül/şemayı okur (JSON, Türkçe)."""
from __future__ import annotations

import os
import subprocess
import tempfile

from . import analiz, llm

SISTEM = """Bir üniversite dersinde tahtanın fotoğrafını okuyan titiz bir asistansın.
Kurallar:
1. Yalnız tahtada gerçekten görünen yazı, formül ve şemayı aktar; uydurma. Okunamayan yeri "[okunamadı]" diye belirt.
2. "metin": tahtadaki yazılar ve formüller satır satır, düz metin. Markdown, LaTeX, $ işareti, ** kullanma; formülü düz yaz (ör. "Need = Max - Allocation", "x^2 + 1").
3. "aciklama": şemanın/yazının ne anlattığı ve derste hangi konuyla ilgili olduğu, 1-3 cümle.
4. "baslik": kısa Türkçe başlık.
5. Ders metni verildiyse tahtayla en ilgili segmentin "no" değerini "ilgili_segment_no" olarak ver; uygun yoksa null.
6. Tahta İngilizce olsa bile baslik ve aciklama TÜRKÇE olsun; "metin" tahtada yazdığı gibi kalsın.
Yalnız geçerli JSON döndür: {"baslik": "string", "metin": "string", "aciklama": "string", "ilgili_segment_no": 1}"""

MAKS_BAGLAM_KARAKTER = 60_000


class TahtaHatasi(RuntimeError):
    pass


def jpg_yap(veri: bytes, mime: str) -> bytes:
    """JPEG değilse ffmpeg ile JPEG'e çevirir (geçici dosyalar silinir)."""
    if (mime or "").lower() in ("image/jpeg", "image/jpg") or veri[:3] == b"\xff\xd8\xff":
        return veri
    giris = cikis = None
    try:
        fd, giris = tempfile.mkstemp(suffix=".img")
        with os.fdopen(fd, "wb") as f:
            f.write(veri)
        fd2, cikis = tempfile.mkstemp(suffix=".jpg")
        os.close(fd2)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", giris, "-frames:v", "1", "-q:v", "3", cikis],
                       check=True, timeout=60)
        with open(cikis, "rb") as f:
            return f.read()
    except (subprocess.SubprocessError, OSError) as e:
        raise TahtaHatasi(f"Görsel JPEG'e çevrilemedi: {e}") from e
    finally:
        for p in (giris, cikis):
            if p and os.path.exists(p):
                os.remove(p)


def _baglam(birlesik_metin: list[dict]) -> str:
    satirlar, toplam = [], 0
    for s in birlesik_metin or []:
        satir = f"[{s.get('no')}] {s.get('metin', '')}"
        toplam += len(satir)
        if toplam > MAKS_BAGLAM_KARAKTER:
            break
        satirlar.append(satir)
    return "\n".join(satirlar)


def oku(jpg: bytes, ders_adi: str, hafta: int, birlesik_metin: list[dict], adim=None) -> dict:
    """Dönüş: {baslik, metin, aciklama, ilgili_segment_no, model}. Görsel destekli modeller (llm zinciri)."""
    if not analiz.anahtar_var():
        raise TahtaHatasi("LLM anahtarı tanımlı değil; tahta okunamadı")
    baglam = _baglam(birlesik_metin)
    istem = f"Ders: {ders_adi} — Hafta {hafta}\n"
    istem += ("Haftanın ders metni (segment no ile):\n" + baglam) if baglam else "Bu hafta için ders metni yok; ilgili_segment_no null olsun."
    try:
        js, model = llm.uret(SISTEM, istem, json_mod=True, gorsel=jpg, adim=adim)
    except llm.LLMHatasi as e:
        raise TahtaHatasi(str(e)[:400]) from e
    if isinstance(js, list):
        js = js[0] if js and isinstance(js[0], dict) else {}
    nolar = {s.get("no") for s in birlesik_metin or []}
    try:
        ilgili = int(js.get("ilgili_segment_no"))
    except (TypeError, ValueError):
        ilgili = None
    return {
        "baslik": str(js.get("baslik") or "Tahta").strip(),
        "metin": str(js.get("metin") or "").strip(),
        "aciklama": str(js.get("aciklama") or "").strip(),
        "ilgili_segment_no": ilgili if ilgili in nolar else None,
        "model": model,
    }
