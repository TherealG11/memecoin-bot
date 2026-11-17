"""Live-Paper-Test der Sprung-Regel (nach beny). Kein echtes Geld, keine Transaktionen.

Datenquelle: Helius-Websocket, logsSubscribe auf das pump.fun-Programm.
Signal:  Kurs steigt in 3 s um mindestens 40 %, mindestens 6 Käufe in diesen 3 s,
         Market Cap 40 bis 395 SOL, höchstens ein Signal pro Coin und Minute.
Einstieg: Preis des ersten Trades ab Signal + Verzögerung (0,5 s und 1 s).
Ausstieg: Preis des ersten Trades ab Einstieg + Haltedauer (4 s und 8 s).
Kosten werden erst in der Auswertung abgezogen.

Aufruf: python3 research/beny/spike_live.py <ausgabe.jsonl> <laufzeit_sekunden>
"""
import asyncio
import collections
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from bot.data.feed import PUMP_PROGRAM, decode_trade_log  # noqa: E402

THR, WIN, NB, LO, HI, COOL = 0.40, 3.0, 6, 40.0, 395.0, 60.0
DELAYS, HOLDS = (0.5, 1.0), (4.0, 8.0)


class Engine:
    def __init__(self, out_path):
        self.out = open(out_path, "a")
        self.recent = collections.defaultdict(collections.deque)   # mint -> (ts, mcap, kind)
        self.last_sig = {}
        self.open = []          # offene Paper-Signale
        self.n_trades = 0
        self.n_signals = 0

    def on_trade(self, ts, mint, kind, mcap):
        self.n_trades += 1
        dq = self.recent[mint]
        dq.append((ts, mcap, kind))
        while dq and dq[0][0] < ts - 10:
            dq.popleft()
        # offene Signale dieses Coins weiterführen
        for s in self.open:
            if s["mint"] != mint:
                continue
            for d in DELAYS:
                k = f"e{d}"
                if k not in s and ts >= s["t"] + d:
                    s[k] = (ts, mcap)
                if k in s:
                    for h in HOLDS:
                        kx = f"x{d}_{h}"
                        if kx not in s and ts >= s[k][0] + h:
                            s[kx] = (ts, mcap)
        # neues Signal?
        if kind == "buy" and LO <= mcap < HI and ts >= self.last_sig.get(mint, 0) + COOL:
            win = [x for x in dq if x[0] >= ts - WIN]
            if len(win) >= 2 and mcap / win[0][1] - 1 >= THR and sum(1 for x in win if x[2] == "buy") >= NB:
                self.last_sig[mint] = ts
                self.n_signals += 1
                self.open.append({"mint": mint, "t": ts, "mcap": mcap, "chg": mcap / win[0][1] - 1})
        self.flush(ts)

    def flush(self, now):
        keep = []
        for s in self.open:
            done = all(f"x{d}_{h}" in s for d in DELAYS for h in HOLDS)
            if done or now > s["t"] + 120:      # nach 2 Minuten ohne Trades abschliessen
                self.out.write(json.dumps(s) + "\n")
            else:
                keep.append(s)
        if len(keep) != len(self.open):
            self.out.flush()
        self.open = keep
        if len(self.recent) > 20000:
            for m in [m for m, dq in self.recent.items() if not dq or dq[-1][0] < now - 30]:
                del self.recent[m]


async def main(out_path, duration):
    import websockets
    key = os.environ["HELIUS_API_KEY"]
    url = f"wss://mainnet.helius-rpc.com/?api-key={key}"
    eng = Engine(out_path)
    sub = {"jsonrpc": "2.0", "id": 1, "method": "logsSubscribe",
           "params": [{"mentions": [PUMP_PROGRAM]}, {"commitment": "processed"}]}
    end = time.time() + duration
    reconnects = 0
    last_status = time.time()
    seen = collections.OrderedDict()
    while time.time() < end:
        try:
            async with websockets.connect(url, ping_interval=20, max_size=2**24) as ws:
                await ws.send(json.dumps(sub))
                while time.time() < end:
                    raw = await asyncio.wait_for(ws.recv(), timeout=30)
                    val = json.loads(raw).get("params", {}).get("result", {}).get("value", {})
                    if not val or val.get("err"):
                        continue
                    sig = val.get("signature")
                    if sig in seen:
                        continue
                    seen[sig] = 1
                    if len(seen) > 50000:
                        seen.popitem(last=False)
                    now = time.time()
                    for line in val.get("logs", []):
                        ev = decode_trade_log(line, now)
                        if ev:
                            eng.on_trade(now, ev.mint, ev.kind, ev.mcap_sol)
                    if now - last_status > 300:
                        print(f"[{time.strftime('%H:%M:%S')}] Trades {eng.n_trades}, Signale {eng.n_signals}, "
                              f"Neuverbindungen {reconnects}", flush=True)
                        last_status = now
        except Exception as e:  # noqa: BLE001
            reconnects += 1
            print(f"getrennt ({type(e).__name__}), neu verbinden", flush=True)
            await asyncio.sleep(2)
    eng.flush(time.time() + 1000)
    print(f"FERTIG Trades {eng.n_trades}, Signale {eng.n_signals}, Neuverbindungen {reconnects}", flush=True)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], float(sys.argv[2])))
