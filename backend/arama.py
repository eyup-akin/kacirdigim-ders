"""Embedding tabanlı indeksleme ve anlamsal arama (Gemini)."""
import json
import os
import re
from pathlib import Path

import numpy as np
from dotenv import load_dotenv
from google import genai
from google.genai import types

KOK = Path(__file__).resolve().parent.parent
load_dotenv(KOK / ".env")
DATA = KOK / "data"
INDEKS = DATA / "indeks.json"
DERSLER = DATA / "dersler.json"

ESIK = 0.65          # en iyi skor bunun altındaysa "konu yok" (ilgisiz ~0.58, ilgili ~0.73+)
SICAKLIK = 0.05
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


def _oku_indeks() -> dict:
    try:
        d = json.loads(INDEKS.read_text(encoding="utf-8"))
        d.setdefault("parcalar", [])
        return d
    except (FileNotFoundError, json.JSONDecodeError):
        return {"model": _embed_model(), "parcalar": []}


def _yaz_indeks(d: dict) -> None:
    INDEKS.parent.mkdir(parents=True, exist_ok=True)
    tmp = INDEKS.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    tmp.replace(INDEKS)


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


def indeksle(ders_id: str, hafta: int, baslik: str, birlesik_metin: list[dict]) -> None:
    hafta = int(hafta)
    parcalar = _grupla(birlesik_metin)
    d = _oku_indeks()
    d["parcalar"] = [p for p in d["parcalar"]
                     if not (p["ders_id"] == ders_id and p["hafta"] == hafta)]
    if parcalar:
        onek = f"Ders: {_ders_adi(ders_id)}. Hafta {hafta}: {baslik}. "
        # indeks tek modelle tutarlı olmalı: doluysa onun modeli, boşsa zincir
        mevcut = d["parcalar"][0:1] and d.get("model")
        vek, kullanilan = _embed([onek + p["metin"] for p in parcalar], "RETRIEVAL_DOCUMENT",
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


def ara(q: str, ders_id: str | None = None) -> dict:
    bos = {"tahmin_ders": None, "ozet": BOSLUK_MESAJI, "haftalar": []}
    idx = _oku_indeks()
    parcalar = idx["parcalar"]
    if ders_id:
        parcalar = [p for p in parcalar if p["ders_id"] == ders_id]
    if not parcalar or not (q or "").strip():
        return bos

    esik = ESIK
    try:
        qv = _embed([q], "RETRIEVAL_QUERY", [idx.get("model") or _embed_model()])[0][0]
        M = np.array([p["vektor"] for p in parcalar], dtype=np.float32)
        M = M / np.maximum(np.linalg.norm(M, axis=1, keepdims=True), 1e-9)
        skor = M @ qv
        yontem = "embedding"
    except Exception as e:  # ör. 429 kota: kelime eşleşmesine düş, 500 verme
        print("embedding hatası, kelime aramasına geçildi:", str(e)[:200])
        skor = _kelime_skor(q, parcalar)
        esik = 0.5
        yontem = "kelime"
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
        z = np.array(ort) / SICAKLIK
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
    d = _oku_indeks()
    d["parcalar"] = [p for p in d["parcalar"]
                     if not (p["ders_id"] == ders_id and p["hafta"] == hafta and p.get("tahta_id"))]
    ogeler = [t for t in tahta or [] if (t.get("metin") or t.get("aciklama") or "").strip()]
    if ogeler:
        onek = f"Ders: {_ders_adi(ders_id)}. Hafta {hafta}: {baslik}. Tahta: "
        metinler = [" ".join(x for x in (t.get("baslik"), t.get("metin"), t.get("aciklama")) if x) for t in ogeler]
        mevcut = d["parcalar"][0:1] and d.get("model")
        vek, kullanilan = _embed([onek + m for m in metinler], "RETRIEVAL_DOCUMENT",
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
    d = _oku_indeks()
    once = len(d["parcalar"])
    d["parcalar"] = [p for p in d["parcalar"] if not (p["ders_id"] == ders_id and p["hafta"] == hafta)]
    if len(d["parcalar"]) != once:
        _yaz_indeks(d)
    return once - len(d["parcalar"])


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
        d = _oku_indeks()  # yalnız test haftalarını (97, 98) sil; başkasının verisine dokunma
        d["parcalar"] = [p for p in d["parcalar"] if p["hafta"] not in (97, 98)]
        _yaz_indeks(d)
        print("\ntest parçaları temizlendi")
