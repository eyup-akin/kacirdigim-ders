"""Embedding tabanlı indeksleme ve anlamsal arama.

İki paralel indeks:
  data/indeks.json         Gemini (gemini-embedding-001), birincil
  data/indeks-nvidia.json  NVIDIA (nvidia/nemotron-3.5-embed-8b), Gemini kotası dolarsa yedek
indeksle/tahta_indeksle/hafta_sil ikisine de yazar; biri başarısız olursa diğeri yine yazılır.
ara(): Gemini sorgu embeddingi → hata (429 vb.) olursa NVIDIA → o da yoksa kelime eşleşmesi.
"""
import json
import logging
import os
import re
from pathlib import Path

import httpx

import numpy as np
from dotenv import load_dotenv
from google import genai
from google.genai import types

KOK = Path(__file__).resolve().parent.parent
load_dotenv(KOK / ".env")
DATA = KOK / "data"
INDEKS = DATA / "indeks.json"
INDEKS_NVIDIA = DATA / "indeks-nvidia.json"
DERSLER = DATA / "dersler.json"

log = logging.getLogger("uvicorn.error")

ESIK = 0.65          # Gemini: en iyi skor bunun altındaysa "konu yok" (ilgisiz ~0.58, ilgili ~0.73+)
SICAKLIK = 0.05
ESIK_NVIDIA = 0.25   # NVIDIA skorları daha düşük dağılır (ilgili ~0.3, ilgisiz ~0.03-0.17)
SICAKLIK_NVIDIA = 0.03
NVIDIA_URL = os.getenv("NVIDIA_URL") or "https://integrate.api.nvidia.com/v1"
NVIDIA_PARTI = 50
PARCA_KELIME = 75    # hedef parça uzunluğu (60-90)
BOSLUK_MESAJI = "Bu konu henüz kayıtlı derslerde geçmiyor."

_client = None


def _istemci():
    global _client
    if _client is None:
        _client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"),
                               http_options=types.HttpOptions(
                                   timeout=60000,
                                   retry_options=types.HttpRetryOptions(attempts=1)))
    return _client


def _embed_model():
    return os.getenv("GEMINI_EMBED_MODEL") or "gemini-embedding-001"


def _embed_zincir(tercih: str | None) -> list[str]:
    z = []
    for m in (tercih, _embed_model(), "gemini-embedding-2"):
        if m and m not in z:
            z.append(m)
    return z


def _embed(metinler: list[str], task: str, modeller: list[str]) -> tuple[np.ndarray, str]:
    """Metinleri vektörle (100'lük partiler); (L2-normalize matris, kullanılan model)."""
    son = None
    for model in modeller:
        try:
            out = []
            for i in range(0, len(metinler), 100):
                r = _istemci().models.embed_content(
                    model=model, contents=metinler[i:i + 100],
                    config=types.EmbedContentConfig(task_type=task))
                out.extend(e.values for e in r.embeddings)
            m = np.array(out, dtype=np.float32)
            n = np.linalg.norm(m, axis=1, keepdims=True)
            return m / np.where(n == 0, 1, n), model
        except Exception as e:
            son = e
    if son is not None and ("429" in str(son) or "RESOURCE_EXHAUSTED" in str(son)):
        raise RuntimeError("Gemini embedding kotası doldu (429); arama indeksi güncellenemedi") from son
    raise son


def _nv_model() -> str:
    return os.getenv("NVIDIA_EMBED_MODEL") or "nvidia/nemotron-3.5-embed-8b"


def _nv_embed(metinler: list[str], input_type: str) -> np.ndarray:
    """NVIDIA embedding (input_type: "passage" | "query"); L2-normalize matris."""
    anahtar = os.getenv("NVIDIA_API_KEY")
    if not anahtar:
        raise RuntimeError("NVIDIA_API_KEY yok")
    out = []
    for i in range(0, len(metinler), NVIDIA_PARTI):
        r = httpx.post(f"{NVIDIA_URL}/embeddings", timeout=120,
                       headers={"Authorization": f"Bearer {anahtar}", "Accept": "application/json"},
                       json={"model": _nv_model(), "input": metinler[i:i + NVIDIA_PARTI],
                             "input_type": input_type, "encoding_format": "float"})
        if r.status_code != 200:
            raise RuntimeError(f"NVIDIA embedding {r.status_code}: {r.text[:200]}")
        veri = sorted(r.json()["data"], key=lambda e: e.get("index", 0))
        out.extend(e["embedding"] for e in veri)
    m = np.array(out, dtype=np.float32)
    n = np.linalg.norm(m, axis=1, keepdims=True)
    return m / np.where(n == 0, 1, n)


def _oku(yol: Path, model: str) -> dict:
    try:
        d = json.loads(yol.read_text(encoding="utf-8"))
        d.setdefault("parcalar", [])
        return d
    except (FileNotFoundError, json.JSONDecodeError):
        return {"model": model, "parcalar": []}


def _yaz(yol: Path, d: dict) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    tmp = yol.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    tmp.replace(yol)


def _oku_indeks() -> dict:
    return _oku(INDEKS, _embed_model())


def _yaz_indeks(d: dict) -> None:
    _yaz(INDEKS, d)


def _oku_nv() -> dict:
    return _oku(INDEKS_NVIDIA, _nv_model())


def _yaz_nv(d: dict) -> None:
    _yaz(INDEKS_NVIDIA, d)


def _her_ikisine(islem: str, gemini_fn, nvidia_fn) -> None:
    """İki indeksi bağımsız güncelle; biri düşerse diğeri yine yazılır. İkisi de düşerse hata fırlat."""
    hatalar = []
    for ad, fn in (("gemini", gemini_fn), ("nvidia", nvidia_fn)):
        try:
            fn()
        except Exception as e:
            log.warning("%s: %s indeksi güncellenemedi: %s", islem, ad, str(e)[:200])
            hatalar.append(f"{ad}: {str(e)[:150]}")
    if len(hatalar) == 2:
        raise RuntimeError(f"{islem}: iki indeks de güncellenemedi ({'; '.join(hatalar)})")


def _ders_adlari() -> dict:
    try:
        return {d["id"]: d.get("ad", d["id"])
                for d in json.loads(DERSLER.read_text(encoding="utf-8"))}
    except Exception:
        return {}


def _ders_adi(ders_id: str) -> str:
    return _ders_adlari().get(ders_id, ders_id)


def _hafta_baslik(ders_id: str, hafta: int) -> str:
    try:
        p = DATA / "dersler" / ders_id / f"hafta-{int(hafta):02d}.json"
        b = json.loads(p.read_text(encoding="utf-8")).get("baslik")
        if b:
            return b
    except Exception:
        pass
    return f"Hafta {hafta}"


def _grupla(segmentler: list[dict]) -> list[dict]:
    """Ardışık segmentleri ~PARCA_KELIME kelimelik parçalara birleştir."""
    parcalar, buf, kelime = [], [], 0
    for s in segmentler:
        metin = (s.get("metin") or "").strip()
        if not metin:
            continue
        buf.append((s.get("no"), metin))
        kelime += len(metin.split())
        if kelime >= PARCA_KELIME:
            parcalar.append(buf)
            buf, kelime = [], 0
    if buf:
        if parcalar and kelime < 30:       # kısa artığı öncekine kat
            parcalar[-1].extend(buf)
        else:
            parcalar.append(buf)
    return [{"segment_bas": b[0][0], "segment_son": b[-1][0],
             "metin": " ".join(m for _, m in b)} for b in parcalar]


def _metin_parcalari(ders_id: str, hafta: int, baslik: str, birlesik_metin: list[dict]) -> tuple[list[dict], list[str]]:
    parcalar = _grupla(birlesik_metin)
    onek = f"Ders: {_ders_adi(ders_id)}. Hafta {hafta}: {baslik}. "
    return parcalar, [onek + p["metin"] for p in parcalar]


def _tahta_parcalari(ders_id: str, hafta: int, baslik: str, tahta: list[dict]) -> tuple[list[dict], list[str], list[str]]:
    ogeler = [t for t in tahta or [] if (t.get("metin") or t.get("aciklama") or "").strip()]
    onek = f"Ders: {_ders_adi(ders_id)}. Hafta {hafta}: {baslik}. Tahta: "
    metinler = [" ".join(x for x in (t.get("baslik"), t.get("metin"), t.get("aciklama")) if x) for t in ogeler]
    return ogeler, metinler, [onek + m for m in metinler]


def _nv_metin_yaz(ders_id: str, hafta: int, parcalar: list[dict], girdiler: list[str]) -> None:
    vek = _nv_embed(girdiler, "passage") if parcalar else []
    d = _oku_nv()
    d["parcalar"] = [p for p in d["parcalar"]
                     if not (p["ders_id"] == ders_id and p["hafta"] == hafta and not p.get("tahta_id"))]
    d["model"] = _nv_model()
    for p, v in zip(parcalar, vek):
        d["parcalar"].append({
            "ders_id": ders_id, "hafta": hafta,
            "segment_bas": p["segment_bas"], "segment_son": p["segment_son"],
            "metin": p["metin"], "vektor": [round(float(x), 6) for x in v]})
    _yaz_nv(d)


def _nv_tahta_yaz(ders_id: str, hafta: int, ogeler: list[dict], metinler: list[str], girdiler: list[str]) -> None:
    vek = _nv_embed(girdiler, "passage") if ogeler else []
    d = _oku_nv()
    d["parcalar"] = [p for p in d["parcalar"]
                     if not (p["ders_id"] == ders_id and p["hafta"] == hafta and p.get("tahta_id"))]
    d["model"] = _nv_model()
    for t, m, v in zip(ogeler, metinler, vek):
        no = t.get("ilgili_segment_no") or 1
        d["parcalar"].append({
            "ders_id": ders_id, "hafta": hafta, "segment_bas": no, "segment_son": no,
            "metin": m, "tahta_id": t.get("id"), "vektor": [round(float(x), 6) for x in v]})
    _yaz_nv(d)


def indeksle(ders_id: str, hafta: int, baslik: str, birlesik_metin: list[dict]) -> None:
    hafta = int(hafta)
    parcalar, girdiler = _metin_parcalari(ders_id, hafta, baslik, birlesik_metin)
    _her_ikisine("indeksle",
                 lambda: _gemini_indeksle(ders_id, hafta, parcalar, girdiler),
                 lambda: _nv_metin_yaz(ders_id, hafta, parcalar, girdiler))


def _gemini_indeksle(ders_id: str, hafta: int, parcalar: list[dict], girdiler: list[str]) -> None:
    d = _oku_indeks()
    # not: önceki sürümle aynı davranış (haftanın tüm parçalarını yeniler; tahta app.py'de ardından yeniden eklenir)
    d["parcalar"] = [p for p in d["parcalar"]
                     if not (p["ders_id"] == ders_id and p["hafta"] == hafta)]
    if parcalar:
        # indeks tek modelle tutarlı olmalı: doluysa onun modeli, boşsa zincir
        mevcut = d["parcalar"][0:1] and d.get("model")
        vek, kullanilan = _embed(girdiler, "RETRIEVAL_DOCUMENT",
                                 [mevcut] if mevcut else _embed_zincir(None))
        d["model"] = kullanilan
        for p, v in zip(parcalar, vek):
            d["parcalar"].append({
                "ders_id": ders_id, "hafta": hafta,
                "segment_bas": p["segment_bas"], "segment_son": p["segment_son"],
                "metin": p["metin"], "vektor": [round(float(x), 6) for x in v]})
    d.setdefault("model", _embed_model())
    _yaz_indeks(d)


def _alinti(metin: str, n: int = 200) -> str:
    metin = " ".join(metin.split())
    if len(metin) <= n:
        return metin
    kes = metin[:n].rsplit(" ", 1)[0]
    return kes + "…"


def _ozetle(q: str, en_iyi: list[dict]) -> str:
    kaynak = "\n\n".join(
        f"[{p['hafta']}. hafta - {_ders_adi(p['ders_id'])}] {p['metin']}" for p in en_iyi)
    prompt = (
        "Bir öğrenci kaçırdığı derste şu konuyu soruyor: "
        f"\"{q}\"\n\nAşağıda derslerden alınmış kayıt parçaları var. Yalnızca bu parçalara "
        "dayanarak Türkçe, 3-5 cümlelik kısa bir konu özeti yaz. Her bilginin sonuna hangi "
        "haftada işlendiğini '(3. hafta)' biçiminde ekle. Parçalarda olmayan bilgiyi UYDURMA; "
        "parçalar soruyu yanıtlamıyorsa bunu açıkça söyle.\n\nPARÇALAR:\n" + kaynak)
    try:
        try:
            from . import llm
        except ImportError:
            import llm  # doğrudan çalıştırma (python arama.py)
        t, model = llm.uret("Kısa, kaynaklı Türkçe ders özeti yazan bir asistansın.", prompt)
        return str(t).strip() or "Özet üretilemedi."
    except Exception as e:
        print("özet hatası:", str(e)[:200])
        return "Özet üretilemedi."


def _kelime_skor(q: str, parcalar: list[dict]) -> np.ndarray:
    """Embedding kullanılamazsa yedek: sorgu köklerinin (ilk 5 harf) parçada geçme oranı."""
    def kokler(m):
        return {w[:5] for w in re.findall(r"(?u)\b\w{3,}\b", m.replace("I", "ı").replace("İ", "i").lower())}
    qk = kokler(q)
    if not qk:
        return np.zeros(len(parcalar), dtype=np.float32)
    return np.array([len(qk & kokler(p["metin"])) / len(qk) for p in parcalar], dtype=np.float32)


def _kosinus(parcalar: list[dict], qv: np.ndarray) -> np.ndarray:
    M = np.array([p["vektor"] for p in parcalar], dtype=np.float32)
    M = M / np.maximum(np.linalg.norm(M, axis=1, keepdims=True), 1e-9)
    return M @ qv


def _skorla(q: str, ders_id: str | None) -> tuple[list[dict], np.ndarray | None, float, float, str]:
    """(parcalar, skor, esik, sicaklik, yontem). Sıra: Gemini → NVIDIA → kelime."""
    def suz(ps):
        return [p for p in ps if p["ders_id"] == ders_id] if ders_id else ps

    g_idx = _oku_indeks()
    g_parca = suz(g_idx["parcalar"])
    if g_parca:
        try:
            qv = _embed([q], "RETRIEVAL_QUERY", [g_idx.get("model") or _embed_model()])[0][0]
            return g_parca, _kosinus(g_parca, qv), ESIK, SICAKLIK, "embedding-gemini"
        except Exception as e:  # ör. 429 kota
            log.warning("Gemini sorgu embeddingi başarısız, NVIDIA'ya geçiliyor: %s", str(e)[:200])

    n_parca = suz(_oku_nv()["parcalar"])
    if n_parca:
        try:
            qv = _nv_embed([q], "query")[0]
            return n_parca, _kosinus(n_parca, qv), ESIK_NVIDIA, SICAKLIK_NVIDIA, "embedding-nvidia"
        except Exception as e:
            log.warning("NVIDIA sorgu embeddingi başarısız, kelime aramasına geçiliyor: %s", str(e)[:200])

    parcalar = g_parca or n_parca
    if not parcalar:
        return [], None, 0.5, SICAKLIK, "kelime"
    return parcalar, _kelime_skor(q, parcalar), 0.5, SICAKLIK, "kelime"


def ara(q: str, ders_id: str | None = None) -> dict:
    bos = {"tahmin_ders": None, "ozet": BOSLUK_MESAJI, "haftalar": []}
    if not (q or "").strip():
        return bos
    parcalar, skor, esik, sicaklik, yontem = _skorla(q, ders_id)
    if not parcalar:
        return bos
    sira = np.argsort(-skor)

    if float(skor[sira[0]]) < esik:
        return {**bos, "yontem": yontem}

    # ders tahmini
    adlar = _ders_adlari()
    ids = sorted({p["ders_id"] for p in parcalar})
    if ders_id:
        tahmin = {"id": ders_id, "ad": adlar.get(ders_id, ders_id), "guven": 1.0}
    else:
        ort = []
        for i in ids:
            s = sorted((float(skor[k]) for k, p in enumerate(parcalar)
                        if p["ders_id"] == i), reverse=True)[:3]
            ort.append(sum(s) / len(s))
        z = np.array(ort) / sicaklik
        z = np.exp(z - z.max())
        g = z / z.sum()
        j = int(np.argmax(g))
        tahmin = {"id": ids[j], "ad": adlar.get(ids[j], ids[j]), "guven": round(float(g[j]), 3)}

    # hafta bazında tekilleştir
    haftalar, goruldu, en_iyi = [], set(), []
    for k in sira:
        p = parcalar[k]
        anahtar = (p["ders_id"], p["hafta"])
        if anahtar in goruldu:
            continue
        goruldu.add(anahtar)
        en_iyi.append(p)
        haftalar.append({
            "ders_id": p["ders_id"], "hafta": p["hafta"],
            "baslik": _hafta_baslik(p["ders_id"], p["hafta"]),
            "alinti": _alinti(p["metin"]), "skor": round(float(skor[k]), 4),
            "segment_no": p["segment_bas"]})
        if len(haftalar) >= 5:
            break

    # özet için en iyi parçalar (tekilleştirmesiz, en fazla 6)
    ozet_parcalar = [parcalar[k] for k in sira[:6] if skor[k] >= esik - 0.05]
    try:
        ozet = _ozetle(q, ozet_parcalar)
    except Exception:
        ozet = "Özet üretilemedi."
    return {"tahmin_ders": tahmin, "ozet": ozet, "haftalar": haftalar, "yontem": yontem}


def tahta_indeksle(ders_id: str, hafta: int, baslik: str, tahta: list[dict]) -> None:
    """Haftanın tahta öğelerini indekse ekler (yalnız "tahta_id"li parçaları yeniler; metin parçalarına dokunmaz)."""
    hafta = int(hafta)
    ogeler, metinler, girdiler = _tahta_parcalari(ders_id, hafta, baslik, tahta)
    _her_ikisine("tahta_indeksle",
                 lambda: _gemini_tahta(ders_id, hafta, ogeler, metinler, girdiler),
                 lambda: _nv_tahta_yaz(ders_id, hafta, ogeler, metinler, girdiler))


def _gemini_tahta(ders_id: str, hafta: int, ogeler: list[dict], metinler: list[str], girdiler: list[str]) -> None:
    d = _oku_indeks()
    d["parcalar"] = [p for p in d["parcalar"]
                     if not (p["ders_id"] == ders_id and p["hafta"] == hafta and p.get("tahta_id"))]
    if ogeler:
        mevcut = d["parcalar"][0:1] and d.get("model")
        vek, kullanilan = _embed(girdiler, "RETRIEVAL_DOCUMENT",
                                 [mevcut] if mevcut else _embed_zincir(None))
        d["model"] = kullanilan
        for t, m, v in zip(ogeler, metinler, vek):
            no = t.get("ilgili_segment_no") or 1
            d["parcalar"].append({
                "ders_id": ders_id, "hafta": hafta, "segment_bas": no, "segment_son": no,
                "metin": m, "tahta_id": t.get("id"), "vektor": [round(float(x), 6) for x in v]})
    d.setdefault("model", _embed_model())
    _yaz_indeks(d)


def hafta_sil(ders_id: str, hafta: int) -> int:
    """Haftanın tüm indeks parçalarını (metin + tahta) siler; silinen parça sayısını döndürür."""
    hafta = int(hafta)
    silinen = []
    for oku, yaz in ((_oku_indeks, _yaz_indeks), (_oku_nv, _yaz_nv)):
        try:
            d = oku()
            once = len(d["parcalar"])
            d["parcalar"] = [p for p in d["parcalar"] if not (p["ders_id"] == ders_id and p["hafta"] == hafta)]
            if len(d["parcalar"]) != once:
                yaz(d)
            silinen.append(once - len(d["parcalar"]))
        except Exception as e:
            log.warning("hafta_sil: indeks güncellenemedi: %s", str(e)[:200])
    return max(silinen or [0])  # iki indeks aynı parçaları tutar; sayıyı ikiye katlama


if __name__ == "__main__":
    import time

    def segs(metinler):
        return [{"no": i + 1, "bas": i * 5.0, "son": i * 5.0 + 5, "metin": m}
                for i, m in enumerate(metinler)]

    isl = [
        "Bugün kilitlenme yani deadlock konusunu işleyeceğiz.",
        "Kilitlenme için dört koşul vardır: karşılıklı dışlama, tut ve bekle, kesintiye uğratılamama ve dairesel bekleme.",
        "Bu dört koşuldan biri bile sağlanmazsa kilitlenme oluşmaz, sınavda mutlaka çıkar.",
        "Kilitlenmeyi önlemek için örneğin kaynaklara sabit bir sıra numarası verilir ve süreçler kaynakları hep bu sırayla ister, böylece dairesel bekleme engellenir.",
        "Bankacı algoritması ise kilitlenmeden kaçınma yöntemidir, sistem güvenli durumda mı diye kontrol eder.",
        "Kilitlenme olduktan sonra süreçlerden birini sonlandırarak ya da kaynağı geri alarak sistemi kurtarabiliriz.",
    ]
    vt = [
        "Bu hafta normalizasyonu anlatacağız, amaç tablolardaki veri tekrarını azaltmaktır.",
        "Birinci normal formda her sütun yalnızca tek bir değer içermelidir, tekrarlayan gruplar olmamalıdır.",
        "İkinci normal formda kısmi bağımlılıklar kaldırılır, her öznitelik birincil anahtarın tamamına bağlı olmalıdır.",
        "Üçüncü normal formda geçişli bağımlılıklar ortadan kaldırılır, böylece veri tutarsızlığı ve fazlalık azalır.",
        "Gereğinden fazla normalizasyon sorgularda çok sayıda birleştirme gerektirir ve performansı düşürebilir.",
    ]
    yedek = DERSLER.read_bytes() if DERSLER.exists() else None
    try:
        if yedek is None:
            print("dersler.json yok -> ders_id kullanılacak")
        t = time.time()
        indeksle("isletim-sistemleri", 97, "Kilitlenme (Deadlock)", segs(isl))
        indeksle("veritabani", 98, "Normalizasyon", segs(vt))
        print(f"indeksleme {time.time()-t:.1f}s, parça:", len(_oku_indeks()["parcalar"]))
        for q, beklenen in [("kilitlenme nasıl önlenir", "isletim-sistemleri"),
                            ("tablo tekrarını azaltma", "veritabani"),
                            ("pizza tarifi nasıl yapılır", None)]:
            r = ara(q)
            td = r["tahmin_ders"]
            print(f"\nSORGU: {q}\n tahmin: {td} beklenen: {beklenen} "
                  f"{'DOĞRU' if (td and td['id']==beklenen) or (td is None and beklenen is None) else 'YANLIŞ'}")
            print(" skorlar:", [(h['ders_id'], h['hafta'], h['skor']) for h in r["haftalar"]])
            print(" özet:", r["ozet"])
            if r["haftalar"]:
                print(" alıntı:", r["haftalar"][0]["alinti"])
    finally:
        for oku, yaz in ((_oku_indeks, _yaz_indeks), (_oku_nv, _yaz_nv)):  # yalnız test haftaları (97, 98)
            d = oku()
            d["parcalar"] = [p for p in d["parcalar"] if p["hafta"] not in (97, 98)]
            yaz(d)
        print("\ntest parçaları temizlendi")
