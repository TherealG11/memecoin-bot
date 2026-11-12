"""Fallback ohne Helius-Key: Wallet-Historie über den öffentlichen Solana-RPC laden
(langsam, stark ratenbegrenzt – gut für Stichproben von einigen hundert Transaktionen).
Liefert dieselbe Struktur wie die Helius-API (accountData / tokenTransfers), damit der
Analyzer unverändert funktioniert."""
from __future__ import annotations

import time

import httpx

RPC = "https://api.mainnet-beta.solana.com"


def _call(c: httpx.Client, rpc: str, method: str, params: list, tries: int = 6):
    for i in range(tries):
        r = c.post(rpc, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).json()
        if "result" in r:
            return r["result"]
        time.sleep(1.5 * (i + 1))
    return None


def fetch_signatures(address: str, limit: int, rpc: str = RPC) -> list[dict]:
    out, before = [], None
    with httpx.Client(timeout=30) as c:
        while len(out) < limit:
            params = [address, {"limit": min(1000, limit - len(out)), **({"before": before} if before else {})}]
            page = _call(c, rpc, "getSignaturesForAddress", params)
            if not page:
                break
            out.extend(page)
            before = page[-1]["signature"]
    return out


def fetch_transactions(address: str, sigs: list[dict], rpc: str = RPC, delay_s: float = 0.6) -> list[dict]:
    """Holt die Transaktionen und baut sie ins Helius-ähnliche Format um."""
    txs = []
    with httpx.Client(timeout=30) as c:
        for i, s in enumerate(sigs):
            if s.get("err"):
                continue
            tx = _call(c, rpc, "getTransaction",
                       [s["signature"], {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 1}])
            time.sleep(delay_s)
            if not tx or not tx.get("meta"):
                continue
            keys = [k["pubkey"] for k in tx["transaction"]["message"]["accountKeys"]]
            signers = {k["pubkey"] for k in tx["transaction"]["message"]["accountKeys"] if k.get("signer")}
            if address not in signers:
                continue          # fremde Transaktion, die die Wallet nur erwähnt (z. B. Copy-Bots)
            meta = tx["meta"]
            acct = []
            if address in keys:
                idx = keys.index(address)
                acct.append({"account": address,
                             "nativeBalanceChange": meta["postBalances"][idx] - meta["preBalances"][idx]})
            pre = {(b["accountIndex"], b["mint"]): b for b in meta.get("preTokenBalances", [])}
            post = {(b["accountIndex"], b["mint"]): b for b in meta.get("postTokenBalances", [])}
            transfers = []
            for key in set(pre) | set(post):
                owner = (post.get(key) or pre.get(key)).get("owner")
                if owner != address:
                    continue
                a0 = float((pre.get(key) or {}).get("uiTokenAmount", {}).get("uiAmount") or 0)
                a1 = float((post.get(key) or {}).get("uiTokenAmount", {}).get("uiAmount") or 0)
                d = a1 - a0
                if d > 0:
                    transfers.append({"toUserAccount": address, "fromUserAccount": "", "mint": key[1], "tokenAmount": d})
                elif d < 0:
                    transfers.append({"fromUserAccount": address, "toUserAccount": "", "mint": key[1], "tokenAmount": -d})
            txs.append({"timestamp": tx["blockTime"], "signature": s["signature"], "transactionError": meta.get("err"),
                        "accountData": acct, "tokenTransfers": transfers})
            if (i + 1) % 25 == 0:
                print(f"  {i + 1}/{len(sigs)} Transaktionen geladen …", flush=True)
    return txs
