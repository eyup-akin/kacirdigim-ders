"""Gemini ile haftanın tüm kayıtlarını birleştirip analiz eder (tek çağrı, JSON çıktı)."""
from __future__ import annotations

import json
import os
import re

from dotenv import load_dotenv

load_dotenv()

SISTEM = """Sen bir üniversite dersinin öğrenci ses kayıtlarından (Whisper transkripti) ders notu çıkaran titiz bir asistansın.
Aynı dersi 1-3 öğrenci ayrı ayrı kaydetti. Görevin bu kayıtları birlikte okuyup TEK bir birleşik ders metni ve analiz üretmek.

Kurallar:
1. Hocanın söylemediği hiçbir şeyi uydurma. Kayıtlarda olmayan bilgi, örnek, tanım veya cümle ekleme.
2. Birleşik metinde kayıtlardaki cümleleri koru: segment metnini kayıttan olduğu gibi al; yalnız bariz yazım/transkripsiyon hatalarını düzelt, yeniden yazma veya özetleme.
3. Birleşik metin için zaman çizelgesi olarak en eksiksiz kaydı ana kayıt seç. Ana kayıtta eksik, gürültülü, kesik veya anlaşılmaz bir yer varsa aynı anın karşılığını diğer kayıttan al: o parçada "kaynak" diğer kaydın id'si, "tamamlandi": true olsun ve "tamamlamalar" listesine Türkçe açıklama ekle (ör. "Kayıt k1'de cümle kesikti, k2'den tamamlandı").
4. Aynı cümle birden fazla kayıtta varsa birleşik metne bir kez yaz (tekrarlama).
5. Tek kayıt varsa birleştirme yapma; segmentleri sırayla al, "tamamlandi" hep false, "tamamlamalar" boş.
6. "llm_puan" (0-1): yalnız hocanın gerçekten vurguladığı (sınav, önemli, dikkat, tekrar tekrar anlatılan temel kural) segmentlere 0.6+ ver; sıradan anlatıma 0-0.2.
7. Özet 3-5 cümle; bölümler birleşik metnin "no" aralıklarını kapsasın; kavramlar yalnız derste geçen terimler, tanım derste söylenene dayansın; 3-5 soru (tur: "klasik" | "coktan_secmeli" | "dogru_yanlis"), cevaplar ders metnine dayansın.
8. "baslik": haftanın konusunu anlatan kısa Türkçe başlık.
Tüm metinler Türkçe olsun. Yalnız geçerli JSON döndür."""

SEMA = """Çıktı JSON şeması:
{
  "baslik": "string",
  "birlesik_metin": [{"no": 1, "bas": 0.0, "son": 4.2, "metin": "string", "kaynak": "k1", "tamamlandi": false, "llm_puan": 0.0}],
  "ozet": "string",
  "bolumler": [{"baslik": "string", "ozet": "string", "bas_no": 1, "son_no": 12}],
  "kavramlar": [{"terim": "string", "tanim": "string"}],
  "sorular": [{"soru": "string", "cevap": "string", "tur": "klasik"}],
  "tamamlamalar": [{"segment_no": 1, "aciklama": "string"}]
}
"bas"/"son" saniye cinsinden, kaynak kaydın zaman damgaları. "no" 1'den başlayıp ardışık artar."""


YEDEK_MODELLER = "gemini-3.6-flash,gemini-3.5-flash"


class AnalizHatasi(RuntimeError):
    pass


def anahtar_var() -> bool:
    load_dotenv(override=True)
    return bool((os.getenv("GEMINI_API_KEY") or "").strip())


def _istem(ders_adi: str, hafta: int, kayitlar: list[dict]) -> str:
    parcalar = [f"Ders: {ders_adi} — Hafta {hafta}", f"Kayıt sayısı: {len(kayitlar)}", SEMA, ""]
    for k in kayitlar:
        parcalar.append(f"### Kayıt {k['id']} ({k.get('kaynak', '')}, {k.get('sure_sn', 0)} sn)")
        for s in k.get("segmentler", []):
            parcalar.append(f"[{s['bas']:.1f}-{s['son']:.1f}] {s['metin']}")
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
    metin = (metin or "").strip()
    try:
        return json.loads(metin)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", metin, re.S)
        if m:
            return json.loads(m.group(0))
        raise


def _normalize(js: dict, kayitlar: list[dict]) -> dict:
    gecerli = {k["id"] for k in kayitlar}
    varsayilan = kayitlar[0]["id"] if kayitlar else "k1"
    bm = []
    for i, s in enumerate(js.get("birlesik_metin") or [], 1):
        metin = str(s.get("metin", "")).strip()
        if not metin:
            continue
        kaynak = s.get("kaynak") if s.get("kaynak") in gecerli else varsayilan
        try:
            puan = min(1.0, max(0.0, float(s.get("llm_puan", 0) or 0)))
        except (TypeError, ValueError):
            puan = 0.0
        bm.append({
            "no": len(bm) + 1, "bas": float(s.get("bas", 0) or 0), "son": float(s.get("son", 0) or 0),
            "metin": metin, "kaynak": kaynak,
            "tamamlandi": bool(s.get("tamamlandi")) and len(kayitlar) > 1, "llm_puan": puan,
        })
    if not bm:
        bm = _ham_birlesik(kayitlar)
    return {
        "baslik": str(js.get("baslik") or "").strip(),
        "birlesik_metin": bm,
        "ozet": str(js.get("ozet") or "").strip(),
        "bolumler": [b for b in (js.get("bolumler") or []) if isinstance(b, dict)],
        "kavramlar": [k for k in (js.get("kavramlar") or []) if isinstance(k, dict)],
        "sorular": [q for q in (js.get("sorular") or []) if isinstance(q, dict)][:5],
        "tamamlamalar": [t for t in (js.get("tamamlamalar") or []) if isinstance(t, dict)] if len(kayitlar) > 1 else [],
    }


def analiz_et(ders_adi: str, hafta: int, kayitlar: list[dict]) -> dict:
    """Haftanın tüm kayıtlarını tek Gemini çağrısıyla birleştirir ve analiz eder.

    Dönüş: baslik, birlesik_metin (llm_puan dahil), ozet, bolumler, kavramlar, sorular, tamamlamalar.
    Anahtar yoksa AnalizHatasi fırlatır.
    """
    if not kayitlar:
        raise AnalizHatasi("Analiz için kayıt yok")
    if not anahtar_var():
        raise AnalizHatasi("GEMINI_API_KEY tanımlı değil; analiz yapılamadı")
    from google import genai
    from google.genai import types

    client = genai.Client(
        api_key=os.getenv("GEMINI_API_KEY").strip(),
        # SDK'nın uzun yeniden deneme döngüsü yerine hızlıca yedek modele geç
        http_options=types.HttpOptions(timeout=180_000, retry_options=types.HttpRetryOptions(attempts=1)),
    )
    birincil = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
    yedekler = [m.strip() for m in os.getenv("GEMINI_YEDEK_MODELLER", YEDEK_MODELLER).split(",") if m.strip()]
    modeller = [birincil] + [m for m in yedekler if m != birincil]
    son_hata: Exception | None = None
    for model in modeller:
        try:
            yanit = client.models.generate_content(
                model=model,
                contents=_istem(ders_adi, hafta, kayitlar),
                config=types.GenerateContentConfig(
                    system_instruction=SISTEM,
                    response_mime_type="application/json",
                    temperature=0.2,
                ),
            )
            js = _json_coz(yanit.text)
            sonuc = _normalize(js, kayitlar)
            sonuc["model"] = model
            return sonuc
        except json.JSONDecodeError as e:
            son_hata = AnalizHatasi(f"Gemini geçerli JSON döndürmedi ({model}): {e}")
        except Exception as e:  # SDK hataları (503 yoğunluk, 404 model yok, zaman aşımı)
            son_hata = AnalizHatasi(f"Gemini çağrısı başarısız ({model}): {str(e)[:200]}")
    raise son_hata or AnalizHatasi("Gemini çağrısı başarısız")


def yedek_analiz(kayitlar: list[dict]) -> dict:
    """Gemini kullanılamazsa minimal, uydurmasız sonuç."""
    return {"baslik": "", "birlesik_metin": _ham_birlesik(kayitlar), "ozet": "", "bolumler": [],
            "kavramlar": [], "sorular": [], "tamamlamalar": []}
