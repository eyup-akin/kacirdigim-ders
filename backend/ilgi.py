"""Ders dışı kayıt kontrolü: yazıya dökülen metin seçilen dersle ilgili mi?

Kayıt kaydedilmeden önce çalışır. İlgisizse KayitReddedildi fırlatılır; hiçbir şey kaydedilmez.
LLM'e ulaşılamazsa kayıt reddedilmez (yanlışlıkla gerçek dersi kaybetmemek için), adımlara not düşülür.
"""
from __future__ import annotations

from . import depo, llm

ESIK = 0.35  # ilgi puanı bunun altındaysa reddet

SISTEM = """Sen bir üniversite ders kaydı denetçisisin. Sana bir dersin adı, o dersin önceki haftalarında işlenen konular
ve yeni yüklenen bir ses kaydının yazıya dökülmüş metninden bir bölüm verilecek. Görevin: bu kaydın gerçekten o derse ait
bir ders anlatımı olup olmadığına karar vermek.
- Ders anlatımı: hoca konu anlatıyor, örnek çözüyor, soru cevaplıyor; konu dersin alanına giriyor. Ders İngilizce olabilir.
- İlgisiz: sohbet, müzik, film/dizi, reklam, başka bir dersin konusu (ör. Veritabanı dersine Tarih anlatımı), boş/anlamsız ses.
- Aynı bölümün yakın bir dersi (ör. Algoritmalar dersine işletim sistemi konusu) şüphelidir: puanı düşür ve gerekçede belirt.
Yalnız JSON döndür: {"ilgili": true|false, "puan": 0.0-1.0, "kayit_konusu": "kısa Türkçe", "gerekce": "tek cümle Türkçe"}"""


class KayitReddedildi(Exception):
    pass


def kontrol_et(ders: dict, hafta: int, segmentler: list[dict], adim) -> None:
    metin = " ".join(s["metin"] for s in segmentler).strip()
    if len(metin.split()) < 8:
        raise KayitReddedildi("Kayıtta anlaşılır bir konuşma bulunamadı (ses boş ya da çok kısa).")
    kelimeler = metin.split()
    ornek = " ".join(kelimeler[:900]) + (" … " + " ".join(kelimeler[-300:]) if len(kelimeler) > 1200 else "")
    onceki = []
    for h in depo.haftalar(ders["id"]):
        if h.get("baslik"):
            onceki.append(f"{h['hafta']}. hafta: {h['baslik']}")
    istem = (f"Ders: {ders['ad']}\nSeçilen hafta: {hafta}\n"
             f"Önceki haftaların konuları: {'; '.join(onceki) or '(henüz yok)'}\n\n"
             f"Yeni kaydın metni:\n{ornek}")
    try:
        sonuc, model = llm.uret(SISTEM, istem, json_mod=True)
    except Exception as e:  # LLM yoksa reddetme
        adim(f"Ders uygunluk kontrolü yapılamadı, kayıt kabul edildi ({str(e)[:80]})")
        return
    puan = float(sonuc.get("puan", 1.0) or 0.0)
    ilgili = bool(sonuc.get("ilgili", True)) and puan >= ESIK
    konu = sonuc.get("kayit_konusu", "")
    gerekce = sonuc.get("gerekce", "")
    if not ilgili:
        raise KayitReddedildi(
            f"Bu kayıt {ders['ad']} dersiyle ilgili görünmüyor (uygunluk %{round(puan * 100)}). "
            f"Kaydın konusu: {konu}. {gerekce} Kayıt kaydedilmedi, ses zaten silindi.")
    adim(f"Ders uygunluk kontrolü geçti (%{round(puan * 100)}, konu: {konu})")
