"""Sentetik transkriptleri çalışan backend'e /metin ucuyla yükler.

Kullanım: .venv/bin/python scripts/yukle_sentetik.py [--url http://127.0.0.1:8000] [--sadece isletim-sistemleri]
Gemini ücretsiz kotası için istekler arasında bekler.
"""
import argparse
import glob
import json
import os
import sys
import time

import httpx

p = argparse.ArgumentParser()
p.add_argument("--url", default="http://127.0.0.1:8000")
p.add_argument("--sadece", default=None)
p.add_argument("--bekle", type=float, default=8.0)
a = p.parse_args()

kok = os.path.join(os.path.dirname(__file__), "..", "data", "sentetik")
dosyalar = sorted(glob.glob(os.path.join(kok, "*.json")))
for yol in dosyalar:
    d = json.load(open(yol, encoding="utf-8"))
    if a.sadece and d["ders_id"] != a.sadece:
        continue
    adres = f"{a.url}/api/dersler/{d['ders_id']}/haftalar/{d['hafta']}/metin"
    t0 = time.time()
    r = httpx.post(adres, json={"kaynak": d["kaynak"], "segmentler": d["segmentler"]}, timeout=300)
    durum = "OK" if r.status_code == 200 else f"HATA {r.status_code}: {r.text[:200]}"
    print(f"{os.path.basename(yol)} -> {durum} ({time.time() - t0:.1f} sn)", flush=True)
    if r.status_code != 200:
        sys.exit(1)
    time.sleep(a.bekle)
