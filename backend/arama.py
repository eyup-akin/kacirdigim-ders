"""Embedding tabanlı indeksleme ve anlamsal arama (Gemini)."""
import json
import os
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
    modeller = []
    yedek = (os.getenv("GEMINI_YEDEK_MODELLER") or "").split(",")
    for m in [os.getenv("GEMINI_MODEL")] + [x.strip() for x in yedek]:
        if m and m not in modeller:
            modeller.append(m)
    son_hata = None
    for m in modeller:  # ilk hatada sıradaki modele geç
        try:
            r = _istemci().models.generate_content(model=m, contents=prompt)
            t = (r.text or "").strip()
            if t:
                return t
        except Exception as e:
            son_hata = e
    print("özet hatası:", str(son_hata)[:200])
    return "Özet üretilemedi."


def ara(q: str, ders_id: str | None = None) -> dict:
    bos = {"tahmin_ders": None, "ozet": BOSLUK_MESAJI, "haftalar": []}
    idx = _oku_indeks()
    parcalar = idx["parcalar"]
    if ders_id:
        parcalar = [p for p in parcalar if p["ders_id"] == ders_id]
    if not parcalar or not (q or "").strip():
        return bos

    qv = _embed([q], "RETRIEVAL_QUERY", [idx.get("model") or _embed_model()])[0][0]
    M = np.array([p["vektor"] for p in parcalar], dtype=np.float32)
    M = M / np.maximum(np.linalg.norm(M, axis=1, keepdims=True), 1e-9)
    skor = M @ qv
    sira = np.argsort(-skor)

    if float(skor[sira[0]]) < ESIK:
        return bos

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
    ozet_parcalar = [parcalar[k] for k in sira[:6] if skor[k] >= ESIK - 0.05]
    return {"tahmin_ders": tahmin, "ozet": _ozetle(q, ozet_parcalar), "haftalar": haftalar}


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
