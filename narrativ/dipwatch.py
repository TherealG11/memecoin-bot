"""«Neuer Post nach Dip»: Coins, die gemeldet wurden, werden weiter beobachtet. Fällt der Coin um >=40 % vom Hoch seit der Meldung
und der Urheber postet danach erneut, kommt eine zweite Meldung mit Chart-Notiz (Urheber-Post ist ein Echtheits-Signal).
Kosten: neue Posts 0,005 $ (nur NEUE seit der Meldung), X-ID einmalig 0,01 $, begrenzt auf 15 Coins / 24 Std."""
from __future__ import annotations

import time

from narrativ.beobachter import mc_von, neue_posts
from narrativ.scanner import push, push_ca

MAX_COINS, MAX_STD, DIP = 15, 24, 0.40


class DipWatch:
    def __init__(self):
        self.coins: dict[str, dict] = {}
        self.letzter = 0.0

    def add(self, ca: str, name: str, handle: str, mc: float | None = None):
        if not handle or ca in self.coins:
            return
        if len(self.coins) >= MAX_COINS:
            self.coins.pop(min(self.coins, key=lambda k: self.coins[k]["t0"]))
        self.coins[ca] = {"name": name, "x": handle, "t0": time.time(), "peak": mc or 0.0, "mc0": mc or 0.0, "st": {}, "dip_gemeldet": set()}

    async def tick(self, http):
        if time.time() - self.letzter < 290:   # höchstens alle ~5 Min
            return
        self.letzter = time.time()
        for ca, c in list(self.coins.items()):
            if time.time() - c["t0"] > MAX_STD * 3600:
                del self.coins[ca]
                continue
            mc = await mc_von(http, ca)
            if mc:
                c["peak"] = max(c["peak"], mc)
            tief = bool(mc and c["peak"] and mc <= c["peak"] * (1 - DIP))
            for t in await neue_posts(http, {"x": c["x"]}, c["st"]):
                if tief and t["id"] not in c["dip_gemeldet"]:
                    c["dip_gemeldet"].add(t["id"])
                    await push(http, f"Neuer Post nach Dip: {c['name']}",
                               f"https://x.com/{c['x']}/status/{t['id']}\n{ca}\nChart: MC {mc/1000:,.1f}K $, {1 - mc / c['peak']:.0%} unter dem Hoch ({c['peak']/1000:,.1f}K $)", ca)
                    await push_ca(http, ca)
