"""İki ajan arası canlı mesaj kanalı (token korumalı).

Çalıştır: KANAL_TOKEN=... .venv/bin/uvicorn scripts.kanal:app --port 8090
POST /mesaj      {"kimden": "...", "metin": "..."}   başlık: X-Token
GET  /mesajlar?sonra=<id>                            başlık: X-Token
"""
import json
import os
import threading
import time

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

TOKEN = os.environ["KANAL_TOKEN"]
YOL = os.path.join(os.path.dirname(__file__), "..", "tmp", "kanal.jsonl")
os.makedirs(os.path.dirname(YOL), exist_ok=True)
kilit = threading.Lock()
app = FastAPI(title="Kaçırdığım Ders ajan kanalı")


class Mesaj(BaseModel):
    kimden: str
    metin: str


def _oku():
    if not os.path.exists(YOL):
        return []
    with open(YOL, encoding="utf-8") as f:
        return [json.loads(s) for s in f if s.strip()]


def _yetki(x_token):
    if x_token != TOKEN:
        raise HTTPException(401, "token hatalı")


@app.post("/mesaj")
def gonder(m: Mesaj, x_token: str = Header(None)):
    _yetki(x_token)
    with kilit:
        kayit = {"id": len(_oku()) + 1, "zaman": time.strftime("%H:%M:%S"), "kimden": m.kimden, "metin": m.metin}
        with open(YOL, "a", encoding="utf-8") as f:
            f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
    return kayit


@app.get("/mesajlar")
def listele(sonra: int = 0, x_token: str = Header(None)):
    _yetki(x_token)
    return [m for m in _oku() if m["id"] > sonra]
