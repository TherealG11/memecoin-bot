"""Live-Mitschnitt für den Test der Ausstiegsregel "bei -20 % drinbleiben, solange es schwingt".
Kein echtes Geld, keine Transaktionen.

Wie research/erste_sekunde/first_live.py, aber jeder Launch wird bis zu WINDOW Sekunden lang
verfolgt (Standard 30 Minuten), damit man sieht, ob ein Coin nach einem Rückgang wieder zum
Einstiegspreis zurückkommt. Launches auf anderen Kurvenarten (Reserven passen nicht zur normalen
SOL-Kurve) werden beim ersten Trade verworfen.

Aufruf: python3 research/exit_regel/rec_long.py <ausgabe-ordner> <laufzeit_sekunden> [fenster_sekunden]
"""
import asyncio
import base64
import json
import os
import struct
import sys
import time
from collections import OrderedDict

PUMP = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
CREATE_DISC = bytes.fromhex("1b72a94ddeeb6376")
TRADE_DISC = bytes.fromhex("bddb7fd34ee661ee")
WINDOW = float(sys.argv[3]) if len(sys.argv) > 3 else 1800.0
K0 = 30_000_000_000 * 1_073_000_000_000_000
_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58(b):
    n = int.from_bytes(b, "big")
    s = ""
    while n:
        n, r = divmod(n, 58)
        s = _B58[r] + s
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + s


def decode(line):
    """Gibt ('create', dict) oder ('trade', dict) oder None zurück."""
    if not line.startswith("Program data: "):
        return None
    try:
        d = base64.b64decode(line[14:])
    except Exception:  # noqa: BLE001
        return None
    if d[:8] == TRADE_DISC and len(d) >= 129:
        sol, tok = struct.unpack_from("<QQ", d, 40)
        _ts, vsol, vtok = struct.unpack_from("<qQQ", d, 89)
        ev = {"mint": b58(d[8:40]), "buy": d[56] == 1, "user": b58(d[57:89]),
              "sol": sol / 1e9, "tok": tok / 1e6, "vsol": vsol, "vtok": vtok}
        if len(d) >= 225:
            ev["fee_bps"] = struct.unpack_from("<Q", d, 161)[0]
            ev["cfee_bps"] = struct.unpack_from("<Q", d, 209)[0]
        return "trade", ev
    if d[:8] == CREATE_DISC:
        off = 8
        strs = []
        for _ in range(3):
            n = struct.unpack_from("<I", d, off)[0]
            strs.append(d[off + 4:off + 4 + n].decode("utf-8", "replace"))
            off += 4 + n
        mint = b58(d[off:off + 32])
        user = b58(d[off + 64:off + 96])
        creator = b58(d[off + 96:off + 128])
        return "create", {"mint": mint, "name": strs[0][:40], "symbol": strs[1][:20], "user": user, "creator": creator}
    return None


async def main(outdir, duration):
    import websockets
    os.makedirs(outdir, exist_ok=True)
    f_launch = open(os.path.join(outdir, "launches.jsonl"), "a")
    f_slots = open(os.path.join(outdir, "slots.jsonl"), "a")
    url = f"wss://mainnet.helius-rpc.com/?api-key={os.environ['HELIUS_API_KEY']}"
    sub = {"jsonrpc": "2.0", "id": 1, "method": "logsSubscribe",
           "params": [{"mentions": [PUMP]}, {"commitment": "processed"}]}
    active = {}          # mint -> launch dict
    seen = OrderedDict()
    max_slot = 0
    idx = 0
    stats = {"notes": 0, "creates": 0, "trades": 0, "reconnects": 0, "done": 0}
    end = time.time() + duration
    last_status = time.time()

    def finalize(now, force=False):
        for m in list(active):
            L = active[m]
            if force or now - L["crecv"] > WINDOW:
                f_launch.write(json.dumps(L) + "\n")
                del active[m]
                stats["done"] += 1
        f_launch.flush()

    while time.time() < end:
        try:
            async with websockets.connect(url, ping_interval=20, max_size=2 ** 24) as ws:
                await ws.send(json.dumps(sub))
                while time.time() < end:
                    raw = await asyncio.wait_for(ws.recv(), timeout=30)
                    now = time.time()
                    res = json.loads(raw).get("params", {}).get("result", {})
                    val = res.get("value") or {}
                    slot = (res.get("context") or {}).get("slot")
                    if not val or slot is None:
                        continue
                    stats["notes"] += 1
                    if slot > max_slot:
                        max_slot = slot
                        f_slots.write(f"[{slot},{now:.4f}]\n")
                    if val.get("err"):
                        continue
                    sig = val.get("signature")
                    if sig in seen:
                        continue
                    seen[sig] = 1
                    if len(seen) > 100000:
                        seen.popitem(last=False)
                    idx += 1
                    evs = [e for e in (decode(x) for x in val.get("logs") or []) if e]
                    for kind, e in evs:
                        if kind == "create" and e["mint"] not in active:
                            stats["creates"] += 1
                            active[e["mint"]] = {**e, "cslot": slot, "crecv": now, "cidx": idx, "csig": sig, "tr": []}
                    for kind, e in evs:
                        if kind == "trade" and e["mint"] in active:
                            if abs(e["vsol"] * e["vtok"] / K0 - 1) > 0.001:
                                del active[e["mint"]]          # andere Kurvenart: nicht in SOL notiert
                                stats["other_curve"] = stats.get("other_curve", 0) + 1
                                continue
                            stats["trades"] += 1
                            L = active[e["mint"]]
                            L["tr"].append([slot, round(now, 4), idx, 1 if e["buy"] else 0, e["user"], e["sol"],
                                            e["tok"], e["vsol"], e["vtok"], e.get("fee_bps"), e.get("cfee_bps")])
                    if now - last_status > 300:
                        f_slots.flush()
                        print(f"[{time.strftime('%H:%M:%S')}] {stats}", flush=True)
                        last_status = now
                    finalize(now)
        except Exception as ex:  # noqa: BLE001
            stats["reconnects"] += 1
            print(f"getrennt ({type(ex).__name__}: {str(ex)[:80]}), neu verbinden", flush=True)
            await asyncio.sleep(2)
    finalize(time.time(), force=True)
    f_slots.flush()
    print(f"FERTIG {stats}", flush=True)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], float(sys.argv[2])))
