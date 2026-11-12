"""Live-Ausführung über die PumpPortal Local-Transaction-API.
Die Transaktion wird von PumpPortal gebaut, aber LOKAL mit deinem Key signiert –
der Key verlässt nie deinen Rechner. Noch NICHT gegen echtes Geld getestet:
erst nach mehreren Wochen Paper-Trading und nur mit Minibeträgen einschalten."""
from __future__ import annotations

import base64
import os

import httpx

from bot.execution.paper import Fill, PaperExecutor
from bot.models import Order, TokenState

TRADE_URL = "https://pumpportal.fun/api/trade-local"


class LiveExecutor:
    def __init__(self, rpc_url: str, costs: dict):
        if os.environ.get("CONFIRM_LIVE") != "yes":
            raise RuntimeError("Live-Modus gesperrt: setze CONFIRM_LIVE=yes, wenn du es wirklich willst.")
        from solders.keypair import Keypair  # nur im Live-Modus nötig
        secret = os.environ.get("BOT_WALLET_SECRET")   # base58, NUR als Umgebungsvariable
        if not secret:
            raise RuntimeError("BOT_WALLET_SECRET fehlt (nur lokal setzen, nie teilen).")
        self.kp = Keypair.from_base58_string(secret)
        self.rpc_url = rpc_url
        self.slippage = costs.get("slippage_pct", 3)
        self.prio = costs.get("priority_fee_sol", 0.0005)
        self.estimator = PaperExecutor(costs["fee_pct"], costs["slippage_pct"], costs["priority_fee_sol"])
        self.http = httpx.Client(timeout=10)

    def execute(self, order: Order, token: TokenState, now: float) -> Fill | None:
        from solders.transaction import VersionedTransaction
        body = {
            "publicKey": str(self.kp.pubkey()),
            "action": order.side,
            "mint": order.mint,
            "amount": order.sol_amount if order.side == "buy" else order.token_amount,
            "denominatedInSol": "true" if order.side == "buy" else "false",
            "slippage": self.slippage,
            "priorityFee": self.prio,
            "pool": "auto",
        }
        r = self.http.post(TRADE_URL, data=body)
        if r.status_code != 200:
            print(f"[live] Order abgelehnt: {r.status_code} {r.text[:200]}")
            return None
        tx = VersionedTransaction.from_bytes(r.content)
        signed = VersionedTransaction(tx.message, [self.kp])
        payload = {"jsonrpc": "2.0", "id": 1, "method": "sendTransaction",
                   "params": [base64.b64encode(bytes(signed)).decode(), {"encoding": "base64", "skipPreflight": True}]}
        res = self.http.post(self.rpc_url, json=payload).json()
        if "error" in res:
            print(f"[live] Senden fehlgeschlagen: {res['error']}")
            return None
        print(f"[live] {order.side} {order.mint} gesendet: {res.get('result')}")
        # Schätzung; die echte Menge sollte später aus der Bestätigung abgeglichen werden.
        return self.estimator.execute(order, token, now)
