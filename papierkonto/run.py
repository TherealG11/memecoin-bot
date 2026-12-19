"""Läuft eine Weile: liest neue Radar-Meldungen aus dem ntfy-Topic, kauft virtuell, verfolgt die Kurse (DexScreener),
schreibt Stand und Bericht ins State-Verzeichnis. Aufruf: python -u -m papierkonto.run --state-dir DIR --dauer MIN
Env: NTFY_TOPIC (nur lesen). Kauft/verkauft nie echt."""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import time

import httpx

from . import core

START_DEFAULT = None  # wird beim ersten Lauf gesetzt
WOCHEN = 2


def laden(d: str) -> dict:
    p = os.path.join(d, "state.json")
    if os.path.exists(p):
        return json.load(open(p))
    now = time.time()
    return {"start": now, "ende": now + WOCHEN * 7 * 86400, "cursor": str(int(now)), "positionen": [], "wartend": [], "gesehen": []}


def speichern(d: str, st: dict):
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, "state.json.tmp")
    json.dump(st, open(tmp, "w"))
    os.replace(tmp, os.path.join(d, "state.json"))
    open(os.path.join(d, "BERICHT.md"), "w").write(core.bericht(st["positionen"], st["start"], st["ende"]))
    with open(os.path.join(d, "trades.csv"), "w") as f:
        f.write("ca,titel,art,urteil,cluster,kategorie,original,phase,mc,alter,entry_ts,entry_preis," +
                ",".join(f"ret_{v.name}" for v in core.VARIANTEN) + "\n")
        for p in st["positionen"]:
            t = p["tags"]
            f.write(",".join([p["ca"], '"' + p["titel"].replace('"', "'") + '"', *(f'"{t.get(k, "?")}"' for k in
                    ("art", "urteil", "cluster", "kategorie", "original", "phase", "mc", "alter")),
                    str(int(p["ts"])), repr(p["entry"]),
                    *(f"{p['exits'][v.name]['ret']:.4f}" if v.name in p["exits"] else "" for v in core.VARIANTEN)]) + "\n")


async def neue_meldungen(http, topic: str, st: dict) -> list[dict]:
    try:
        r = await http.get(f"https://ntfy.sh/{topic}/json", params={"poll": "1", "since": st["cursor"]}, timeout=30)
        r.raise_for_status()
    except httpx.HTTPError as e:
        print(f"[papier] ntfy: {e}", flush=True)
        return []
    out = []
    for line in r.text.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get("event") != "message":
            continue
        st["cursor"] = ev["id"]
        ca = core.extract_ca(ev)
        if not ca:
            continue
        out.append({"ca": ca, "ts": ev.get("time", time.time()), "title": ev.get("title", ""), "tags": core.tags_von(ev)})
    return out


async def kurse(http, cas: list[str]) -> dict:
    """ca -> {price, mcap, dex, created_ms} vom Pool mit der meisten Liquidität."""
    res = {}
    for i in range(0, len(cas), 30):
        chunk = cas[i:i + 30]
        try:
            r = await http.get("https://api.dexscreener.com/tokens/v1/solana/" + ",".join(chunk), timeout=20)
            if r.status_code != 200:
                continue
            best = {}
            for p in r.json() or []:
                ca = (p.get("baseToken") or {}).get("address")
                if not ca or not p.get("priceUsd"):
                    continue
                liq = ((p.get("liquidity") or {}).get("usd")) or 0
                if ca not in best or liq > best[ca][0]:
                    best[ca] = (liq, p)
            for ca, (_, p) in best.items():
                res[ca] = {"price": float(p["priceUsd"]), "mcap": float(p.get("marketCap") or p.get("fdv") or 0),
                           "dex": p.get("dexId", ""), "created": p.get("pairCreatedAt")}
        except (httpx.HTTPError, ValueError) as e:
            print(f"[papier] dexscreener: {e}", flush=True)
    return res


async def runde(http, topic: str, st: dict):
    now = time.time()
    if now <= st["ende"]:
        for s in await neue_meldungen(http, topic, st):
            pid = f"{s['ca']}|{s['tags']['art']}"
            if pid in st["gesehen"]:
                continue
            st["gesehen"].append(pid)
            s["versuche"] = 0
            st["wartend"].append(s)
    offen = [p for p in st["positionen"] if p["offen"]]
    cas = list({p["ca"] for p in offen} | {s["ca"] for s in st["wartend"]})
    if not cas:
        return
    q = await kurse(http, cas)
    for p in offen:
        k = q.get(p["ca"])
        core.tick(p, k["price"] if k else None, now)
    rest = []
    for s in st["wartend"]:
        k = q.get(s["ca"])
        if k:
            alter = (now - k["created"] / 1000) / 60 if k.get("created") else None
            pos = core.neue_position(s, k["price"], k["mcap"], k["dex"], alter, now)
            st["positionen"].append(pos)
            print(f"[papier] gekauft {s['title']} {s['ca']} @{k['price']:.3g} {pos['tags']}", flush=True)
        else:
            s["versuche"] += 1
            if s["versuche"] < 10:   # ca. 10 Minuten warten, bis der Coin einen Kurs hat
                rest.append(s)
            else:
                print(f"[papier] kein Kurs, nicht gekauft: {s['ca']}", flush=True)
                st.setdefault("ohne_kurs", []).append({"ca": s["ca"], "titel": s["title"], "ts": s["ts"]})
    st["wartend"] = rest


async def main_async(a):
    topic = os.environ.get("NTFY_TOPIC")
    if not topic:
        raise SystemExit("NTFY_TOPIC fehlt")
    st = laden(a.state_dir)
    ende = time.time() + a.dauer * 60
    async with httpx.AsyncClient() as http:
        while True:
            await runde(http, topic, st)
            speichern(a.state_dir, st)
            if time.time() + a.pause >= ende:
                break
            await asyncio.sleep(a.pause)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state-dir", default="papierkonto_state")
    ap.add_argument("--dauer", type=float, default=25, help="Minuten")
    ap.add_argument("--pause", type=float, default=60, help="Sekunden zwischen Runden")
    a = ap.parse_args()
    asyncio.run(main_async(a))


if __name__ == "__main__":
    main()
