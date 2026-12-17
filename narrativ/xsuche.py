"""Einmalige X-Suche zu einem Coin: wer postet darüber, Follower, Likes. Ergebnis per ntfy.
  X_BEARER_TOKEN=... NTFY_TOPIC=... python -m narrativ.xsuche "<CA> OR Babelofun OR \\$BABELO"
Kosten: 0,005 $ pro gelesenem Post (max 30), zählt im Tageslimit mit."""
import asyncio
import os
import sys
import time

import httpx

from narrativ.scanner import push
from narrativ.xcheck import API, COST_POST, can_spend, record


async def main(q: str):
    now = time.time()
    if not can_spend(COST_POST * 30, now):
        await push(httpx.AsyncClient(), "X-Suche", "Ausgabenlimit erreicht")
        return
    async with httpx.AsyncClient() as http:
        r = await http.get(f"{API}/tweets/search/recent", timeout=20,
                           headers={"Authorization": f"Bearer {os.environ['X_BEARER_TOKEN']}"},
                           params={"query": q + " -is:retweet", "max_results": 30, "tweet.fields": "created_at,public_metrics",
                                   "expansions": "author_id", "user.fields": "username,public_metrics,created_at"})
        if r.status_code != 200:
            await push(http, "X-Suche Fehler", f"HTTP {r.status_code}: {r.text[:150]}")
            return
        d = r.json()
        tw = d.get("data", [])
        record(COST_POST * len(tw), now)
        users = {u["id"]: u for u in d.get("includes", {}).get("users", [])}
        rows = sorted(tw, key=(lambda t: t["created_at"]) if False else (lambda t: -float(t["created_at"][5:7] + t["created_at"][8:10] + t["created_at"][11:13] + t["created_at"][14:16])) if os.environ.get("XS_ZEIT") else (lambda t: -users.get(t["author_id"], {}).get("public_metrics", {}).get("followers_count", 0)))
        lines = []
        for t in rows[:int(os.environ.get('XS_MAX', '8'))]:
            u = users.get(t["author_id"], {})
            f = u.get("public_metrics", {}).get("followers_count", 0)
            lines.append(f"@{u.get('username')} {f:,} Follower, {t['public_metrics']['like_count']} Likes, {t['created_at'][5:16]}\n"
                         f"{t['text'][:int(os.environ.get('XS_LEN', '90'))]!r}\nhttps://x.com/{u.get('username')}/status/{t['id']}")
        txt = f"{len(tw)} Posts gefunden\n\n" + "\n\n".join(lines) if tw else "Keine Posts in den letzten 7 Tagen gefunden."
        print(txt)
        await push(http, "X-Suche Ergebnis", txt[:3900])

# Rohergebnisse gehen NIE auf Amens ntfy-Topic, nur auf ein separates Debug-Topic
os.environ["NTFY_TOPIC"] = os.environ.get("NTFY_TOPIC", "x") + "-dbg"
os.environ.pop("TELEGRAM_TOKEN", None)
asyncio.run(main(sys.argv[1]))
