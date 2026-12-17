"""Weg 2: liest die NEUEN Posts bestimmter X-Konten (Liste in konten.json) und meldet CAs daraus per ntfy.
Meldung = X-Link + CA. Keine Holder-Checks. Kauft/verkauft nie.

  X_BEARER_TOKEN=... NTFY_TOPIC=... python -m narrativ.xkonten --dauer 330
Kosten: User-ID einmalig 0,01 $ pro Konto (wird gespeichert), danach 0,005 $ pro NEUEM Post (since_id).
Teilt das Tages-/Monatslimit mit xcheck (X_MAX_USD_DAY / X_MAX_USD_MONTH)."""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import time

import httpx

from narrativ.scanner import push, push_ca
from narrativ.xcheck import API, COST_POST, COST_USER, can_spend, record
from narrativ.xfirst import extract_cas, gt, kategorie_von

HERE = os.path.dirname(os.path.abspath(__file__))
KONTEN = os.path.join(HERE, "konten.json")
STATE = os.path.join(HERE, "xkonten_state.json")


async def runde(http, st: dict, konten: list[str], head: dict):
    now = time.time()
    for h in konten:
        k = st["konten"].setdefault(h.lower(), {})
        if "id" not in k:
            if not can_spend(COST_USER, now):
                return
            r = await http.get(f"{API}/users/by/username/{h}", headers=head, timeout=15)
            record(COST_USER, now)
            if r.status_code != 200 or "data" not in r.json():
                print(f"[konten] @{h}: nicht gefunden (HTTP {r.status_code})", flush=True)
                k["id"] = ""
                continue
            k["id"] = r.json()["data"]["id"]
        if not k["id"]:
            continue
        if not can_spend(COST_POST * 5, now):
            print("[konten] Ausgabenlimit erreicht", flush=True)
            return
        params = {"max_results": 5, "exclude": "retweets,replies", "tweet.fields": "created_at,entities"}
        if k.get("since_id"):
            params["since_id"] = k["since_id"]
        r = await http.get(f"{API}/users/{k['id']}/tweets", params=params, headers=head, timeout=20)
        if r.status_code != 200:
            print(f"[konten] @{h}: HTTP {r.status_code}", flush=True)
            continue
        tweets = r.json().get("data", [])
        record(COST_POST * len(tweets), now)
        if tweets:
            first = "since_id" not in k
            k["since_id"] = max(t["id"] for t in tweets)
            if first:   # erster Lauf: nur den Stand merken, nichts Altes melden
                continue
        for t in tweets:
            for ca in extract_cas(t):
                if ca in st["gesehen"]:
                    continue
                st["gesehen"][ca] = now
                info = (await gt(http, f"/tokens/{ca}/info")).get("data", {}).get("attributes") or {}
                await push(http, f"Call von @{h}: {info.get('name') or ca[:6]}",
                           f"https://x.com/{h}/status/{t['id']}\n{ca}\n{kategorie_von(info)}", ca)
                await push_ca(http, ca)
    json.dump(st, open(STATE, "w"))


async def main_async(a):
    if not os.environ.get("X_BEARER_TOKEN"):
        raise SystemExit("X_BEARER_TOKEN fehlt")
    konten = json.load(open(KONTEN))["konten"]
    st = json.load(open(STATE)) if os.path.exists(STATE) else {}
    st.setdefault("konten", {})
    st.setdefault("gesehen", {})
    head = {"Authorization": f"Bearer {os.environ['X_BEARER_TOKEN']}"}
    end = time.time() + a.dauer * 60 if a.dauer else None
    async with httpx.AsyncClient() as http:
        while True:
            try:
                await runde(http, st, konten, head)
            except Exception as e:
                print(f"[konten] Fehler: {type(e).__name__} {e}", flush=True)
            if not end or time.time() > end:
                return
            await asyncio.sleep(a.intervall * 60)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dauer", type=float, default=0)
    ap.add_argument("--intervall", type=float, default=20)
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
