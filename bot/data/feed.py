"""Live-Feed (kostenlos, ohne API-Key):
  • neue Launches  → PumpPortal WebSocket (subscribeNewToken)
  • alle Trades    → Solana-RPC logsSubscribe auf das pump.fun-Programm; die TradeEvents
                     werden direkt aus den Programm-Logs dekodiert.
Jedes Event wird zusätzlich als JSONL gespeichert, damit wir später Backtests fahren können."""
from __future__ import annotations

import asyncio
import base64
import json
import os
import struct
import time

from bot.models import Event

PUMP_PROGRAM = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
TRADE_EVENT_PREFIX = "Program data: vdt/007mYe"   # base64 des Anchor-Diskriminators von TradeEvent
STANDARD_K = 30_000_000_000 * 1_073_000_000_000_000   # virtuelle SOL × virtuelle Token der normalen Kurve
_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58encode(b: bytes) -> str:
    n = int.from_bytes(b, "big")
    s = ""
    while n:
        n, r = divmod(n, 58)
        s = _B58[r] + s
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + s


def decode_trade_log(line: str, now: float) -> Event | None:
    """Dekodiert ein pump.fun-TradeEvent aus einer 'Program data:'-Logzeile."""
    if not line.startswith(TRADE_EVENT_PREFIX):
        return None
    try:
        d = base64.b64decode(line[len("Program data: "):])
        mint = b58encode(d[8:40])
        sol, tok = struct.unpack_from("<QQ", d, 40)
        is_buy = d[56] == 1
        user = b58encode(d[57:89])
        _ts, vsol, vtok = struct.unpack_from("<qQQ", d, 89)
    except (ValueError, struct.error, IndexError):
        return None
    if vsol == 0 or vtok == 0:
        return None
    # Nur die normale SOL-Kurve: dort ist das Produkt der virtuellen Reserven fest
    # (30 SOL × 1,073 Mrd. Token). Viele neue Coins laufen auf anderen Kurven, z. B. in
    # einem anderen Token notiert. Deren "SOL"-Werte sind keine SOL, also ignorieren.
    if abs(vsol * vtok / STANDARD_K - 1) > 0.001:
        return None
    mcap_sol = vsol / vtok * 1e6          # (vsol/1e9 SOL) / (vtok/1e6 Token) × 1e9 Supply
    return Event(now, "buy" if is_buy else "sell", mint, user, sol / 1e9, tok / 1e6, mcap_sol)


async def _launches(url: str, q: asyncio.Queue) -> None:
    import websockets
    backoff = 1
    while True:
        try:
            async with websockets.connect(url, ping_interval=20, max_size=2**22) as ws:
                await ws.send(json.dumps({"method": "subscribeNewToken"}))
                print("[feed] Launches verbunden (PumpPortal)")
                backoff = 1
                async for raw in ws:
                    ev = Event.from_pumpportal(json.loads(raw), time.time())
                    if ev and ev.kind == "create":
                        await q.put(ev)
        except (OSError, websockets.WebSocketException) as e:
            print(f"[feed] Launch-Feed getrennt ({e}), neuer Versuch in {backoff}s")
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60)


async def _trades(rpc_ws: str, q: asyncio.Queue) -> None:
    import websockets
    backoff = 1
    sub = {"jsonrpc": "2.0", "id": 1, "method": "logsSubscribe",
           "params": [{"mentions": [PUMP_PROGRAM]}, {"commitment": "processed"}]}
    while True:
        try:
            async with websockets.connect(rpc_ws, ping_interval=20, max_size=2**24) as ws:
                await ws.send(json.dumps(sub))
                print("[feed] Trades verbunden (Solana-RPC)")
                backoff = 1
                async for raw in ws:
                    msg = json.loads(raw)
                    val = msg.get("params", {}).get("result", {}).get("value", {})
                    if not val or val.get("err"):
                        continue
                    now = time.time()
                    for line in val.get("logs", []):
                        ev = decode_trade_log(line, now)
                        if ev:
                            await q.put(ev)
        except (OSError, websockets.WebSocketException) as e:
            print(f"[feed] Trade-Feed getrennt ({e}), neuer Versuch in {backoff}s")
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60)


async def run_feed(engine, url: str, record_file: str | None, rpc_ws: str | None = None,
                   tick_s: float = 1.0, status_every_s: float = 60.0) -> None:
    rpc_ws = rpc_ws or os.environ.get("SOLANA_WS_URL", "wss://api.mainnet-beta.solana.com")
    rec = None
    if record_file:
        os.makedirs(os.path.dirname(record_file) or ".", exist_ok=True)
        rec = open(record_file, "a")
    q: asyncio.Queue = asyncio.Queue(maxsize=100_000)
    tasks = [asyncio.create_task(_launches(url, q)), asyncio.create_task(_trades(rpc_ws, q))]
    last_tick = last_status = time.time()
    seen = {"create": 0, "trade": 0, "replayed": 0}
    # Trades aus dem Launch-Block kommen über den RPC oft VOR der Create-Meldung von PumpPortal an
    # (genau dort kaufen die Same-Block-Sniper). Wir puffern sie kurz und spielen sie beim Create nach.
    pending: dict[str, list] = {}
    recent: dict[tuple, float] = {}       # Duplikat-Filter: der RPC liefert Logs gelegentlich doppelt
    synth_mcap = float(os.environ.get("SYNTH_CREATE_MAX_MCAP", "60"))

    def record_and_apply(e: Event) -> None:
        seen["create" if e.kind == "create" else "trade"] += 1
        if rec:
            rec.write(json.dumps(e.__dict__) + "\n")
        engine.on_event(e)

    try:
        while True:
            try:
                ev = await asyncio.wait_for(q.get(), timeout=tick_s)
            except asyncio.TimeoutError:
                ev = None
            now = time.time()
            if ev and ev.kind != "create":
                key = (ev.kind, ev.mint, ev.trader, round(ev.sol_amount, 9), round(ev.token_amount, 6))
                if now - recent.get(key, 0) < 3.0:
                    ev = None                      # Duplikat
                else:
                    recent[key] = now
                    if len(recent) > 50000:
                        for k in [k for k, t in recent.items() if t < now - 10]:
                            del recent[k]
            # Launch, den PumpPortal verpasst hat: erster Trade eines unbekannten Coins nahe am Startpreis
            if ev and ev.kind == "buy" and ev.mint not in engine.tokens and ev.mint not in pending \
                    and 0 < ev.mcap_sol <= synth_mcap:
                seen["synth"] = seen.get("synth", 0) + 1
                record_and_apply(Event(ev.ts, "create", ev.mint, "", 0.0, 0.0, ev.mcap_sol,
                                       meta={"synthetic": True, "first_buyer": ev.trader}))
            if ev and ev.kind == "create":
                record_and_apply(ev)
                for e in pending.pop(ev.mint, []):
                    seen["replayed"] += 1
                    record_and_apply(e)
            elif ev and (ev.mint in engine.tokens or ev.trader in engine.watch_wallets):
                record_and_apply(ev)
            elif ev and len(pending) < 5000:
                pending.setdefault(ev.mint, []).append(ev)
            if len(pending) >= 5000 or (int(now) % 10 == 0 and pending):
                for m in [m for m, evs in pending.items() if evs[-1].ts < now - 15]:
                    del pending[m]
            if now - last_tick >= tick_s:
                engine.tick(now)
                last_tick = now
                if rec:
                    rec.flush()
            if now - last_status >= status_every_s:
                r = engine.report()
                print(f"[status] Launches {seen['create']} (davon {seen.get('synth', 0)} aus Trades rekonstruiert), Trades {seen['trade']} ({seen['replayed']} nachgespielt), verfolgt {len(engine.tokens)}, "
                      f"offen {r['open_positions']}, geschlossen {r['closed_trades']}, "
                      f"PnL {r['realized_pnl_sol']:+.4f} SOL, Cash {r['cash_sol']:.4f} SOL")
                last_status = now
    finally:
        for t in tasks:
            t.cancel()


def load_events(path: str):
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                yield Event(**json.loads(line))
