"""NVIDIA embedding indeksini (data/indeks-nvidia.json) sıfırdan kurar.

data/dersler/*/hafta-*.json dosyalarındaki birlesik_metin ve tahta öğelerini
nvidia/nemotron-3.5-embed-8b ile vektörler. Gemini indeksine ve kotasına dokunmaz.

Kullanım: .venv/bin/python scripts/nvidia_indeksle.py [--sadece <ders_id>] [--kuru]
  --sadece  yalnız bu dersi yeniden kur (diğer derslerin parçaları korunur)
  --kuru    embedding istemeden kaç parça çıkacağını yazdır
"""
import argparse
import json
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from backend import arama  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--sadece", default=None)
p.add_argument("--kuru", action="store_true")
a = p.parse_args()

dosyalar = sorted((arama.DATA / "dersler").glob("*/hafta-*.json"))
if a.sadece:
    dosyalar = [d for d in dosyalar if d.parent.name == a.sadece]

yeni, girdiler = [], []
for yol in dosyalar:
    try:
        h = json.loads(yol.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"ATLANDI {yol}: {e}")
        continue
    ders_id, hafta = h.get("ders_id") or yol.parent.name, int(h.get("hafta") or yol.stem.split("-")[-1])
    baslik = h.get("baslik") or f"Hafta {hafta}"
    parcalar, g = arama._metin_parcalari(ders_id, hafta, baslik, h.get("birlesik_metin") or [])
    for parca, girdi in zip(parcalar, g):
        yeni.append({"ders_id": ders_id, "hafta": hafta, "segment_bas": parca["segment_bas"],
                     "segment_son": parca["segment_son"], "metin": parca["metin"]})
        girdiler.append(girdi)
    ogeler, metinler, g = arama._tahta_parcalari(ders_id, hafta, baslik, h.get("tahta") or [])
    for t, m, girdi in zip(ogeler, metinler, g):
        no = t.get("ilgili_segment_no") or 1
        yeni.append({"ders_id": ders_id, "hafta": hafta, "segment_bas": no, "segment_son": no,
                     "metin": m, "tahta_id": t.get("id")})
        girdiler.append(girdi)
    print(f"{ders_id} h{hafta}: {len(parcalar)} metin + {len(ogeler)} tahta parçası")

print(f"toplam {len(yeni)} parça, model {arama._nv_model()}")
if a.kuru or not yeni:
    sys.exit(0)

t = time.time()
vek = arama._nv_embed(girdiler, "passage")
for parca, v in zip(yeni, vek):
    parca["vektor"] = [round(float(x), 6) for x in v]

d = arama._oku_nv() if a.sadece else {"parcalar": []}
if a.sadece:
    d["parcalar"] = [x for x in d["parcalar"] if x["ders_id"] != a.sadece]
d["model"] = arama._nv_model()
d["parcalar"].extend(yeni)
arama._yaz_nv(d)
print(f"yazıldı: {arama.INDEKS_NVIDIA} ({len(d['parcalar'])} parça, {len(vek[0])} boyut, {time.time() - t:.1f} sn)")
