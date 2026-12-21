"""Coin-Check Website: CA einfügen, Urteil bekommen, Link teilen. Öffentliche Trefferliste unter /verlauf.

  pip install -r coincheck/requirements.txt
  HELIUS_API_KEY=... uvicorn coincheck.app:app --port 8000

Ohne HELIUS_API_KEY läuft alles ausser Dev-Akte und Funding-Cluster (öffentlicher Solana-RPC)."""
from __future__ import annotations

import asyncio
import html
import os
import time
from collections import defaultdict, deque

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from coincheck import verlauf
from coincheck.pruefung import DS, gueltige_ca, pruefe

HERE = os.path.dirname(os.path.abspath(__file__))
SEITE = os.path.join(HERE, "static", "index.html")
CACHE_S, MAX_PRO_MIN = 180, 10

app = FastAPI(title="Coin-Check", docs_url=None, redoc_url=None)
_cache: dict[str, tuple[float, dict]] = {}
_laufend: dict[str, asyncio.Task] = {}
_anfragen: dict[str, deque] = defaultdict(deque)
_http: httpx.AsyncClient | None = None
_letzte_nachpruefung = 0.0


async def http() -> httpx.AsyncClient:
    global _http
    if _http is None:
        _http = httpx.AsyncClient(headers={"user-agent": "coincheck/0.1"})
    return _http


def zu_viele(ip: str) -> bool:
    q, now = _anfragen[ip], time.time()
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= MAX_PRO_MIN:
        return True
    q.append(now)
    return False


def seite(titel: str = "", beschreibung: str = "") -> HTMLResponse:
    with open(SEITE, encoding="utf-8") as f:
        s = f.read()
    if titel:
        s = s.replace("<title>Coin-Check</title>", f"<title>{html.escape(titel)}</title>")
        s = s.replace('content="Ist dieser Solana-Coin echt? CA einfügen, klares Urteil bekommen."', f'content="{html.escape(beschreibung)}"')
        s = s.replace('content="Coin-Check"', f'content="{html.escape(titel)}"')
    return HTMLResponse(s)


@app.get("/", response_class=HTMLResponse)
async def start():
    return seite()


@app.get("/verlauf", response_class=HTMLResponse)
async def verlauf_seite():
    return seite("Coin-Check: Trefferliste", "Alle Urteile von Coin-Check und was 24 Stunden später daraus wurde.")


@app.get("/c/{ca}", response_class=HTMLResponse)
async def coin_seite(ca: str):
    hit = _cache.get(ca)
    if hit and not hit[1].get("fehler"):
        r = hit[1]
        return seite(f"{r['name']} ({r['symbol']}): {r['urteil']['de']} | Coin-Check", f"{r['urteil']['satz_de']} {r['urteil']['satz_en']}")
    return seite()


@app.get("/api/check/{ca}")
async def api_check(ca: str, request: Request):
    ca = ca.strip()
    if not gueltige_ca(ca):
        return JSONResponse({"fehler": "ungueltige_ca"}, status_code=400)
    hit = _cache.get(ca)
    if hit and time.time() - hit[0] < CACHE_S:
        return hit[1]
    if zu_viele(request.client.host if request.client else "?"):
        return JSONResponse({"fehler": "zu_viele"}, status_code=429)
    if ca not in _laufend:   # gleiche CA gleichzeitig von mehreren Leuten: nur einmal prüfen
        _laufend[ca] = asyncio.create_task(pruefe(ca, await http()))
    try:
        r = await _laufend[ca]
    finally:
        _laufend.pop(ca, None)
    _cache[ca] = (time.time(), r)
    if len(_cache) > 2000:
        for kk in sorted(_cache, key=lambda x: _cache[x][0])[:500]:
            _cache.pop(kk, None)
    verlauf.speichere(r)
    return r


async def nachpruefen():
    offen = verlauf.offene()
    if not offen:
        return
    h = await http()
    cas = list({e["ca"] for e in offen})[:300]
    mcs: dict[str, float | None] = {ca: None for ca in cas}
    for i in range(0, len(cas), 30):
        try:
            for p in (await h.get(f"{DS}/tokens/v1/solana/{','.join(cas[i:i + 30])}", timeout=15)).json() or []:
                a = (p.get("baseToken") or {}).get("address")
                mc = float(p.get("marketCap") or p.get("fdv") or 0)
                if a in mcs and (mcs[a] is None or mc > mcs[a]):
                    mcs[a] = mc
        except Exception:
            for ca in cas[i:i + 30]:
                mcs.pop(ca, None)   # Abfrage fehlgeschlagen: später nochmal, nicht als «tot» werten
    verlauf.trage_ein(mcs)


@app.get("/api/verlauf")
async def api_verlauf():
    global _letzte_nachpruefung
    if time.time() - _letzte_nachpruefung > 600:
        _letzte_nachpruefung = time.time()
        asyncio.create_task(nachpruefen())
    return {"statistik": verlauf.statistik(), "liste": verlauf.liste()}


@app.get("/favicon.svg")
async def favicon():
    return FileResponse(os.path.join(HERE, "static", "favicon.svg"), media_type="image/svg+xml")
