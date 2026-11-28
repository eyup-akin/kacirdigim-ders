"""Gemini ile haftanın tüm kayıtlarını birleştirip analiz eder (tek çağrı, JSON çıktı)."""
from __future__ import annotations

import json
import os
import re

from dotenv import load_dotenv

from . import llm

load_dotenv()

SISTEM = """Sen bir üniversite dersinin öğrenci ses kayıtlarından (Whisper transkripti) ders notu çıkaran titiz bir asistansın.
Aynı dersi 1-3 öğrenci ayrı ayrı kaydetti. Her segment "k1#5" gibi bir kimlikle verilir (kayıt id + segment no).
Birleşik ders metnini SEN YAZMIYORSUN; kod kuracak. Sen yalnız hangi segmentlerin kullanılacağını ve analizi döndürürsün.

Kurallar:
1. Hocanın söylemediği hiçbir şeyi uydurma. Kayıtlarda olmayan bilgi, örnek, tanım ekleme.
2. "ana_kayit": zaman çizelgesi olarak en eksiksiz kaydın id'si.
3. Birden çok kayıt varsa "eslemeler": ana kayıtta eksik, gürültülü, kesik veya anlaşılmaz bir yer varsa diğer kayıttaki karşılığını göster.
   {"tur": "degistir", "ana": "k1#7", "yerine": "k2#6", "aciklama": "..."} → ana kaydın 7. segmenti yerine k2'nin 6. segmenti kullanılır.
   {"tur": "ekle", "ana": "k1#7", "yerine": "k2#8", "aciklama": "..."} → k2'nin 8. segmenti ana kaydın 7. segmentinden SONRA araya eklenir (ana kayıtta hiç olmayan bir cümle).
   Aynı cümle iki kayıtta da düzgünse eşleme yazma. Tek kayıt varsa "eslemeler" boş liste.
   "aciklama" Türkçe olsun (ör. "Kayıt k1'de cümle kesikti, k2'den tamamlandı").
4. "onemli": yalnız hocanın gerçekten vurguladığı (sınav, önemli, dikkat, tekrar tekrar anlatılan temel kural) segmentler, {"id": "k1#12", "puan": 0.6-1.0}. Sıradan anlatımı yazma. En fazla 15 öğe.
5. Özet 3-5 cümle; "bolumler" ana kaydın segment kimlikleriyle aralık versin ("bas": "k1#1", "son": "k1#12"), tüm dersi sırayla kapsasın; kavramlar yalnız derste geçen terimler, tanım derste söylenene dayansın; 3-5 soru (tur: "klasik" | "coktan_secmeli" | "dogru_yanlis"), cevaplar ders metnine dayansın.
6. "baslik": haftanın konusunu anlatan kısa Türkçe başlık.
7. DİL: Ders hangi dilde olursa olsun (ör. İngilizce) baslik, ozet, bolumler, kavramlar (terimin orijinal adı parantez içinde kalabilir), sorular, cevaplar ve aciklamalar TÜRKÇE olsun.
Yalnız geçerli JSON döndür."""

SEMA = """Çıktı JSON şeması:
{
  "baslik": "string",
  "ana_kayit": "k1",
  "eslemeler": [{"tur": "degistir", "ana": "k1#7", "yerine": "k2#6", "aciklama": "string"}],
  "onemli": [{"id": "k1#12", "puan": 0.8}],
  "ozet": "string",
  "bolumler": [{"baslik": "string", "ozet": "string", "bas": "k1#1", "son": "k1#12"}],
  "kavramlar": [{"terim": "string", "tanim": "string"}],
  "sorular": [{"soru": "string", "cevap": "string", "tur": "klasik"}]
}"""


YEDEK_MODELLER = "gemini-3.6-flash,gemini-3.5-flash"


class AnalizHatasi(RuntimeError):
    pass


def anahtar_var() -> bool:
    return llm.anahtar_var()


def _istem(ders_adi: str, hafta: int, kayitlar: list[dict]) -> str:
    parcalar = [f"Ders: {ders_adi} — Hafta {hafta}", f"Kayıt sayısı: {len(kayitlar)}", SEMA, ""]
    for k in kayitlar:
        parcalar.append(f"### Kayıt {k['id']} ({k.get('kaynak', '')}, {k.get('sure_sn', 0)} sn)")
        for i, s in enumerate(k.get("segmentler", []), 1):
            parcalar.append(f"{k['id']}#{i} [{s['bas']:.0f}s] {s['metin']}")
        parcalar.append("")
    return "\n".join(parcalar)


def _ham_birlesik(kayitlar: list[dict]) -> list[dict]:
    """LLM yoksa: en uzun kaydı olduğu gibi birleşik metin yapar."""
    if not kayitlar:
        return []
    ana = max(kayitlar, key=lambda k: (len(k.get("segmentler", [])), k.get("sure_sn", 0)))
    return [
        {"no": i, "bas": s["bas"], "son": s["son"], "metin": s["metin"], "kaynak": ana["id"], "tamamlandi": False, "llm_puan": 0.0}
        for i, s in enumerate(ana.get("segmentler", []), 1)
    ]


def _json_coz(metin: str) -> dict:
    return llm.json_coz(metin)


def _kimlik(deger, segler: dict) -> tuple[str, int] | None:
    """"k1#5" → ("k1", 5); geçersizse None."""
    m = re.fullmatch(r"\s*(k\d+)\s*#\s*(\d+)\s*", str(deger or ""))
    if not m:
        return None
    kid, no = m.group(1), int(m.group(2))
    if kid not in segler or not 1 <= no <= len(segler[kid]):
        return None
    return kid, no


def _puan(x) -> float:
    try:
        return min(1.0, max(0.0, float(x or 0)))
    except (TypeError, ValueError):
        return 0.0


def _normalize(js: dict, kayitlar: list[dict]) -> dict:
    """LLM'in eşleme/puan çıktısından birleşik metni KOD kurar (metin LLM'e yazdırılmaz)."""
    segler = {k["id"]: k.get("segmentler", []) for k in kayitlar}
    ana = js.get("ana_kayit")
    if ana not in segler or not segler[ana]:
        ana = max(kayitlar, key=lambda k: (len(k.get("segmentler", [])), k.get("sure_sn", 0)))["id"]
    coklu = len(kayitlar) > 1
    degistir: dict[int, tuple] = {}
    ekle: dict[int, list] = {}
    kullanilan: set = set()
    for e in (js.get("eslemeler") or []) if coklu else []:
        if not isinstance(e, dict):
            continue
        a, y = _kimlik(e.get("ana"), segler), _kimlik(e.get("yerine"), segler)
        if not a or not y or a[0] != ana or y[0] == ana or y in kullanilan:
            continue
        kullanilan.add(y)
        aciklama = str(e.get("aciklama") or f"Kayıt {ana}'de eksik kısım {y[0]}'den tamamlandı").strip()
        if e.get("tur") == "ekle":
            ekle.setdefault(a[1], []).append((y, aciklama))
        elif a[1] not in degistir:
            degistir[a[1]] = (y, aciklama)
    puanlar = {}
    for o in js.get("onemli") or []:
        if isinstance(o, dict) and (k := _kimlik(o.get("id"), segler)):
            puanlar[k] = max(puanlar.get(k, 0.0), _puan(o.get("puan")))
    bm, tamamlamalar, harita = [], [], {}

    def _ekle(kid: str, no: int, tamam: bool, aciklama: str | None):
        s = segler[kid][no - 1]
        metin = str(s.get("metin", "")).strip()
        if not metin:
            return
        n = len(bm) + 1
        bm.append({"no": n, "bas": float(s.get("bas", 0) or 0), "son": float(s.get("son", 0) or 0),
                   "metin": metin, "kaynak": kid, "tamamlandi": tamam, "llm_puan": puanlar.get((kid, no), 0.0)})
        harita.setdefault((kid, no), n)
        if tamam and aciklama:
            tamamlamalar.append({"segment_no": n, "aciklama": aciklama})

    for no in range(1, len(segler[ana]) + 1):
        if no in degistir:
            (kid, yno), ac = degistir[no]
            _ekle(kid, yno, True, ac)
            harita.setdefault((ana, no), len(bm))
        else:
            _ekle(ana, no, False, None)
        for (kid, yno), ac in ekle.get(no, []):
            _ekle(kid, yno, True, ac)
    if not bm:
        bm = _ham_birlesik(kayitlar)

    def _no(deger, varsayilan: int) -> int:
        k = _kimlik(deger, segler)
        if k and k in harita:
            return harita[k]
        try:
            return min(len(bm), max(1, int(deger)))
        except (TypeError, ValueError):
            return varsayilan

    bolumler = []
    for b in js.get("bolumler") or []:
        if not isinstance(b, dict):
            continue
        bolumler.append({"baslik": str(b.get("baslik") or "").strip(), "ozet": str(b.get("ozet") or "").strip(),
                         "bas_no": _no(b.get("bas", b.get("bas_no")), 1),
                         "son_no": _no(b.get("son", b.get("son_no")), len(bm))})
    return {
        "baslik": str(js.get("baslik") or "").strip(),
        "birlesik_metin": bm,
        "ozet": str(js.get("ozet") or "").strip(),
        "bolumler": bolumler,
        "kavramlar": [k for k in (js.get("kavramlar") or []) if isinstance(k, dict)],
        "sorular": [q for q in (js.get("sorular") or []) if isinstance(q, dict)][:5],
        "tamamlamalar": tamamlamalar if coklu else [],
    }


def analiz_et(ders_adi: str, hafta: int, kayitlar: list[dict], adim=None) -> dict:
    """Haftanın tüm kayıtlarını tek LLM çağrısıyla analiz eder (llm.py zinciri).

    LLM birleşik metni yazmaz; eşleme + puan döndürür, metni _normalize kurar.
    Dönüş: baslik, birlesik_metin (llm_puan dahil), ozet, bolumler, kavramlar, sorular, tamamlamalar, model.
    """
    if not kayitlar:
        raise AnalizHatasi("Analiz için kayıt yok")
    if not anahtar_var():
        raise AnalizHatasi("LLM anahtarı (NVIDIA_API_KEY / GEMINI_API_KEY) tanımlı değil; analiz yapılamadı")
    try:
        js, model = llm.uret(SISTEM, _istem(ders_adi, hafta, kayitlar), json_mod=True, adim=adim)
    except llm.LLMHatasi as e:
        raise AnalizHatasi(str(e)[:400]) from e
    if isinstance(js, list):
        js = js[0] if js and isinstance(js[0], dict) else {}
    sonuc = _normalize(js, kayitlar)
    sonuc["model"] = model
    return sonuc


def yedek_analiz(kayitlar: list[dict]) -> dict:
    """Gemini kullanılamazsa minimal, uydurmasız sonuç."""
    return {"baslik": "", "birlesik_metin": _ham_birlesik(kayitlar), "ozet": "", "bolumler": [],
            "kavramlar": [], "sorular": [], "tamamlamalar": []}
