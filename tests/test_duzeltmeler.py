"""Bakım düzeltmeleri için birim testleri (LLM/ağ çağrısı yok).

Çalıştırma: .venv/bin/python -m unittest -v tests.test_duzeltmeler
"""
import json
import tempfile
import time
import unittest
from pathlib import Path

from backend import isler, stt, tahta


class SegmentBolme(unittest.TestCase):
    def _kontrol(self, ozgun, parcalar):
        self.assertEqual(parcalar[0]["bas"], ozgun["bas"])
        self.assertEqual(parcalar[-1]["son"], ozgun["son"])
        for a, b in zip(parcalar, parcalar[1:]):
            self.assertEqual(a["son"], b["bas"], "parçalar boşluksuz ardışık olmalı")
        self.assertEqual(" ".join(p["metin"] for p in parcalar).split(), ozgun["metin"].split(),
                         "metin kaybolmamalı / değişmemeli")

    def test_cumle_sonlarindan_bolunur(self):
        metin = ("Bugün birleştirme sıralamasını işleyeceğiz. Önce diziyi ikiye bölüyoruz. "
                 "Sonra her yarıyı ayrı ayrı sıralıyoruz! Peki bu neden hızlı? "
                 "Çünkü her seviyede toplam iş doğrusal… Seviye sayısı da log n kadar.")
        seg = {"bas": 100.0, "son": 128.0, "metin": metin}
        p = stt.segmentleri_bol([seg])
        self._kontrol(seg, p)
        self.assertGreaterEqual(len(p), 3)
        for x in p:
            self.assertLessEqual(x["son"] - x["bas"], stt.UZUN_SN)
            self.assertRegex(x["metin"], r"[.?!…]$", "parça cümle sonunda bitmeli")

    def test_noktalama_yoksa_virgul_sonra_kelime(self):
        virgullu = ", ".join(f"burada {i}. olmayan uzun bir yan cümle var" for i in range(1, 9))
        virgullu = virgullu.replace(".", "")
        seg = {"bas": 0.0, "son": 26.0, "metin": virgullu}
        p = stt.segmentleri_bol([seg])
        self._kontrol(seg, p)
        self.assertGreaterEqual(len(p), 3)
        self.assertTrue(all(x["metin"].endswith(",") for x in p[:-1]), "virgülden bölünmeli")

        duz = " ".join(["kelime"] * 90)
        seg2 = {"bas": 5.0, "son": 33.0, "metin": duz}
        p2 = stt.segmentleri_bol([seg2])
        self._kontrol(seg2, p2)
        self.assertGreaterEqual(len(p2), 3)
        for x in p2:
            self.assertLessEqual(x["son"] - x["bas"], stt.UZUN_SN)

    def test_zaman_karakter_uzunluguna_orantili(self):
        kisa, uzun = "Kısa cümle burada.", "Bu ise çok daha uzun olan ve daha fazla zaman kaplayan ikinci cümle."
        metin = " ".join([kisa, uzun, kisa, uzun])
        seg = {"bas": 0.0, "son": 20.0, "metin": metin}
        p = stt.segmentleri_bol([seg])
        self._kontrol(seg, p)
        toplam = sum(len(x["metin"]) for x in p)
        for x in p:
            self.assertAlmostEqual(x["son"] - x["bas"], 20.0 * len(x["metin"]) / toplam, delta=0.02)

    def test_kisa_segmentlere_dokunulmaz(self):
        segs = [{"bas": 0.0, "son": 4.2, "metin": "Merhaba. Bugün başlıyoruz."},
                {"bas": 4.2, "son": 16.2, "metin": "Tam on iki saniye. Sınırda kalır."}]
        self.assertEqual(stt.segmentleri_bol(segs), segs)

    def test_seyrek_uzun_segment_bolunmez(self):
        # gerçek örnek (algoritmalar hafta-05): 28,4 sn, 18 kelime; sürenin çoğu sessizlik
        seg = {"bas": 447.84, "son": 476.26, "metin": "the nth Fibonacci number, you check whether "
                                                       "you're in the base case this way. So F is just"}
        self.assertEqual(stt.segmentleri_bol([seg]), [seg])

    def test_whisper_yanitindan(self):
        js = {"segments": [{"start": 0, "end": 3.5, "text": " Kısa giriş."},
                           {"start": 3.5, "end": 31.5, "text": " " + "Bir iki üç dört beş altı. " * 12}]}
        p = stt._segmentler(js)
        self.assertEqual(p[0], {"bas": 0.0, "son": 3.5, "metin": "Kısa giriş."})
        self.assertGreater(len(p), 3)
        self.assertEqual(p[-1]["son"], 31.5)


class TahtaEslestirme(unittest.TestCase):
    BM = [
        {"no": 1, "bas": 0, "son": 5, "metin": "Bugün sıralama algoritmalarına giriş yapacağız."},
        {"no": 2, "bas": 5, "son": 10, "metin": "Ekleme sıralaması her elemanı sıralı kısma yerleştirir."},
        {"no": 3, "bas": 10, "son": 15, "metin": "Birleştirme sıralaması diziyi ikiye böler ve birleştirir."},
        {"no": 4, "bas": 15, "son": 20, "metin": "Yığın veri yapısı öncelik kuyruğu için kullanılır."},
    ]

    def test_en_benzer_segment(self):
        t = [{"baslik": "Birleştirme sıralaması", "metin": "merge: diziyi ikiye böl, sırala, birleştir"}]
        self.assertEqual(tahta.segment_eslestir(t, self.BM), [3])

    def test_ilgisiz_tahta_null(self):
        t = [{"baslik": "Fotosentez", "metin": "klorofil ışık enerjisi glikoz"}]
        self.assertEqual(tahta.segment_eslestir(t, self.BM), [None])

    def test_numaralar_degisince_yeniden_hesaplanir(self):
        h = {"birlesik_metin": self.BM, "tahta": [{"baslik": "Yığın", "metin": "öncelik kuyruğu yığın veri yapısı",
                                                   "ilgili_segment_no": 4}]}
        tahta.hafta_tahtalarini_eslestir(h)
        self.assertEqual(h["tahta"][0]["ilgili_segment_no"], 4)
        # başa iki yeni segment eklendi: aynı cümle artık 6. segment
        yeni = [{"no": 1, "bas": 0, "son": 3, "metin": "Günaydın arkadaşlar."},
                {"no": 2, "bas": 3, "son": 6, "metin": "Ödevler cuma teslim."}]
        yeni += [{**s, "no": s["no"] + 2} for s in self.BM]
        h["birlesik_metin"] = yeni
        tahta.hafta_tahtalarini_eslestir(h)
        self.assertEqual(h["tahta"][0]["ilgili_segment_no"], 6)

    def test_ingilizce_buyuk_I_eslesir(self):
        # _kucuk "I"yı Türkçe "ı" yapar; "Insertion" yine "insertion" ile eşleşmeli
        bm = [{"no": 1, "metin": "So today's lecture is on sorting."},
              {"no": 2, "metin": "I want to discuss a particular algorithm that's called insertion sort."},
              {"no": 3, "metin": "Then we will look at merge and recurrences."}]
        t = [{"baslik": "Ekleme Sıralaması", "metin": "Insertion Sort\ninsert A[i] into [okunamadı]"}]
        self.assertEqual(tahta.segment_eslestir(t, bm), [2])

    def test_metin_yoksa_null(self):
        self.assertEqual(tahta.segment_eslestir([{"baslik": "x", "metin": "y"}], []), [None])


class KaliciIsKaydi(unittest.TestCase):
    def setUp(self):
        self.eski = isler.IS_DOSYASI, dict(isler._isler)
        self.dizin = tempfile.TemporaryDirectory()
        isler.IS_DOSYASI = Path(self.dizin.name) / "isler.json"
        isler._isler.clear()

    def tearDown(self):
        isler.IS_DOSYASI, eski = self.eski
        isler._isler.clear()
        isler._isler.update(eski)
        self.dizin.cleanup()

    def test_yaz_oku_ve_yarim_isler_hata(self):
        def is_fonk(j):
            j.adim("adım 1", 0.5)
            j.adimlar.append("adım 2 (liste görünümünden)")
            return {"buyuk": "hafta"}

        b = isler.gonder("kayit", "algoritmalar", 93, is_fonk, ["Ses alındı"])
        for _ in range(100):
            if isler.getir(b["is_id"], hafta_ekle=False)["durum"] == "tamam":
                break
            time.sleep(0.02)
        dosya = json.loads(isler.IS_DOSYASI.read_text(encoding="utf-8"))
        self.assertEqual(dosya[-1]["durum"], "tamam")
        self.assertIn("adım 2 (liste görünümünden)", dosya[-1]["adimlar"])
        self.assertNotIn("hafta", dosya[-1], "hafta dosyaya yazılmamalı")
        # yeniden başlatma benzetimi: yarım kalmış iş ekle, belleği boşalt, dosyadan yükle
        dosya.append({"is_id": "yarim01", "tur": "kayit", "ders_id": "algoritmalar", "hafta_no": 93,
                      "durum": "yazıya_dokuluyor", "ilerleme": 0.3, "adimlar": ["Ses alındı"],
                      "ses_silindi": False, "hata": None, "olusturma": "x", "sira": 999})
        isler.IS_DOSYASI.write_text(json.dumps(dosya), encoding="utf-8")
        isler._isler.clear()
        isler._yukle()
        y = isler.getir("yarim01")
        self.assertEqual(y["durum"], "hata")
        self.assertEqual(y["hata"], "Sunucu yeniden başladı, iş yarım kaldı; lütfen kaydı tekrar yükleyin. "
                                    "Ses zaten silinmişti.")
        self.assertTrue(y["ses_silindi"])
        self.assertEqual(isler.getir(b["is_id"])["durum"], "tamam")
        self.assertEqual(isler.liste()[0]["is_id"], "yarim01")
        self.assertEqual(json.loads(isler.IS_DOSYASI.read_text())[-1]["durum"], "hata", "düzeltme diske yazılmalı")

    def test_en_cok_100_is(self):
        for i in range(105):
            isler._isler[f"i{i}"] = {"is_id": f"i{i}", "durum": "tamam", "_sira": i, "adimlar": []}
        with isler._kilit:
            isler._kaydet()
        dosya = json.loads(isler.IS_DOSYASI.read_text())
        self.assertEqual(len(dosya), 100)
        self.assertEqual(dosya[0]["is_id"], "i5")


if __name__ == "__main__":
    unittest.main()
