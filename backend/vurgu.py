"""Hibrit vurgu skoru: ipucu ifadeler + TF-IDF/tekrar + LLM puanı."""
from __future__ import annotations

import re
from collections import Counter

AGIRLIK = {"ipucu": 0.4, "tekrar": 0.3, "llm": 0.3}
ESIK = 0.35
EN_AZ, EN_COK = 3, 6

IPUCLARI = [
    (r"sınav\w*", "sınav"), (r"vize\w*|final\w*", "sınav"), (r"önemli\w*", "önemli"),
    (r"dikkat\w*", "dikkat"), (r"bunu\s+bil\w*", "bunu bilin"), (r"\bçıkar\b|\bçıkacak\w*|\bçıkabilir\w*|\bsorarım\b|\bsoracağım\b", "sınavda çıkar"),
    (r"unutma\w*", "unutmayın"), (r"altını\s+çiz\w*", "altını çizin"), (r"not\s+al\w*", "not alın"),
    (r"kritik\w*", "kritik"), (r"mutlaka", "mutlaka"), (r"tekrar\s+ediyorum|bir\s+daha\s+söylüyorum", "tekrar ediyorum"),
    (r"aklınızda\s+bulunsun|aklınızda\s+tutun", "aklınızda tutun"), (r"en\s+çok\s+karıştırılan|sık\s+yapılan\s+hata", "sık hata"),
    # İngilizce dersler için
    (r"\bexams?\b|\bquiz\w*|\bmidterm\w*|\bfinal\s+exam", "exam"), (r"\bimportant\b|\bcrucial\b|\bkey\s+(point|idea|insight)", "important"),
    (r"\bremember\b|\bdon'?t\s+forget", "remember"), (r"\bpay\s+attention|\bnote\s+that|\bkeep\s+in\s+mind", "pay attention"),
    (r"\byou\s+(need|have)\s+to\s+know|\bmake\s+sure\s+you", "you need to know"), (r"\bproblem\s+set\b|\bhomework\b", "problem set"),
]
_IPUCU_RE = [(re.compile(r, re.I | re.U), ad) for r, ad in IPUCLARI]

DURAK = set("""ve veya ile de da ki bu şu o bir çok daha en için gibi ama fakat ancak yani şimdi işte evet hayır
ne neden nasıl mi mı mu mü ben sen biz siz onlar bunu şunu onu buna şuna ona bunun şunun onun burada şurada orada
var yok olarak olan olur oluyor olduğu kadar sonra önce her hep hiç diye değil gerek lazım tamam arkadaşlar hocam
bakın bakalım diyelim mesela yine tabii aslında zaten bütün tüm kendi böyle şöyle öyle""".split()) | set("""
that this these those there their they them then than what when where which while with would will your yours
have has had having been being were from into onto about over under just like know going really right okay yeah
want need make made also some something anything thing things very much more most here because could should
does doing done said says actually basically kind sort well good great sure lets let's gonna wanna""".split())


def _kucuk(s: str) -> str:
    return s.replace("I", "ı").replace("İ", "i").lower()


def ipucu_puani(metin: str) -> tuple[float, list[str]]:
    bulunan = []
    for rx, ad in _IPUCU_RE:
        if rx.search(_kucuk(metin)) and ad not in bulunan:
            bulunan.append(ad)
    if "sınavda çıkar" in bulunan and "sınav" in bulunan:
        bulunan.remove("sınav")
    puan = 0.0 if not bulunan else min(1.0, 0.7 + 0.15 * (len(bulunan) - 1))
    return puan, bulunan


def zaman_bicim(sn: float) -> str:
    sn = int(max(0, sn or 0))
    return f"{sn // 60:02d}:{sn % 60:02d}"


def _kokler(metin: str) -> list[str]:
    """Kaba Türkçe kök: 4+ harfli, durak olmayan kelimelerin ilk 6 harfi."""
    return [w[:6] for w in re.findall(r"(?u)\b\w{4,}\b", _kucuk(metin)) if w not in DURAK and not w.isdigit()]


def _tekrar_puanlari(metinler: list[str]) -> list[tuple[float, list[tuple[str, int]]]]:
    """Her segmentin TF-IDF ile seçilen anahtar terimlerinin hafta genelindeki tekrar sayısına göre puan."""
    n = len(metinler)
    if n == 0:
        return []
    yuzey: dict[str, Counter] = {}
    for m in metinler:
        for w in re.findall(r"(?u)\b\w{4,}\b", _kucuk(m)):
            yuzey.setdefault(w[:6], Counter())[w] += 1
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer

        vek = TfidfVectorizer(analyzer=_kokler)
        X = vek.fit_transform(metinler)
        terimler = vek.get_feature_names_out()
        idf = vek.idf_
    except ValueError:
        return [(0.0, []) for _ in metinler]
    tum = Counter(k for m in metinler for k in _kokler(m))
    sonuc = []
    for i in range(n):
        satir = X.getrow(i)
        # anahtar terim: hafta içi tekrar x IDF (her yerde geçen dolgu kelimeleri bastırır)
        en_iyi = sorted(satir.indices, key=lambda j: -(tum.get(terimler[j], 0) * idf[j]))[:3]
        anah = []
        for j in en_iyi:
            kok = terimler[j]
            ad = yuzey.get(kok, Counter({kok: 1})).most_common(1)[0][0]
            anah.append((ad, tum.get(kok, 0)))
        tekrar = max((c for _, c in anah), default=0)
        # 1 kez geçen terim 0, 5+ kez geçen 1.0
        sonuc.append((min(1.0, max(0.0, (tekrar - 1) / 4)), anah))
    return sonuc


def _neden(ipucu: list[str], anah: list[tuple[str, int]], llm: float) -> str:
    parcalar = []
    if ipucu:
        parcalar.append("Hoca " + ", ".join(f"'{i}'" for i in ipucu) + " dedi")
    tekrarli = [(t, c) for t, c in anah if c >= 2]
    if tekrarli:
        t, c = max(tekrarli, key=lambda x: x[1])
        parcalar.append(f"'{t}' terimi derste {c} kez geçti")
    if llm >= 0.6:
        parcalar.append("yapay zekâ bu kısmı vurgulanan bir nokta olarak işaretledi")
    metin = "; ".join(parcalar)
    return (metin[0].upper() + metin[1:]) if metin else "Derste öne çıkan bir kısım"


def vurgulari_hesapla(birlesik_metin: list[dict]) -> list[dict]:
    if not birlesik_metin:
        return []
    tekrarlar = _tekrar_puanlari([s["metin"] for s in birlesik_metin])
    adaylar = []
    for s, (tek, anah) in zip(birlesik_metin, tekrarlar):
        ip, ip_list = ipucu_puani(s["metin"])
        llm = float(s.get("llm_puan", 0) or 0)
        skor = AGIRLIK["ipucu"] * ip + AGIRLIK["tekrar"] * tek + AGIRLIK["llm"] * llm
        adaylar.append({
            "metin": s["metin"], "neden": _neden(ip_list, anah, llm), "skor": round(skor, 3),
            "sinyaller": {"ipucu": round(ip, 2), "tekrar": round(tek, 2), "llm": round(llm, 2)},
            "segment_no": s["no"], "zaman": zaman_bicim(s.get("bas", 0)),
        })
    adaylar.sort(key=lambda v: -v["skor"])
    secilen = [a for a in adaylar if a["skor"] >= ESIK][:EN_COK]
    if len(secilen) < EN_AZ:
        secilen = [a for a in adaylar if a["skor"] >= 0.15][:EN_AZ]
    return sorted(secilen, key=lambda v: v["segment_no"])
