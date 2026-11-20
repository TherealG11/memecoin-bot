import base64
import struct
import unittest

from bot.data.feed import decode_trade_log

DISC = bytes.fromhex("bddb7fd34ee661ee")


def trade_line(vsol, vtok, sol=1_000_000_000, tok=30_000_000_000_000, buy=True):
    d = DISC + bytes(32) + struct.pack("<QQ", sol, tok) + bytes([1 if buy else 0]) + bytes(32)
    d += struct.pack("<qQQ", 1_800_000_000, vsol, vtok) + bytes(120)
    return "Program data: " + base64.b64encode(d).decode()


class FeedDecodeTests(unittest.TestCase):
    def test_standard_curve_is_decoded(self):
        k = 30_000_000_000 * 1_073_000_000_000_000
        vsol = 31_000_000_000
        ev = decode_trade_log(trade_line(vsol, k // vsol), 1.0)
        self.assertIsNotNone(ev)
        self.assertEqual(ev.kind, "buy")
        self.assertAlmostEqual(ev.mcap_sol, vsol / (k // vsol) * 1e6, places=6)

    def test_other_curve_types_are_ignored(self):
        # z. B. eine Kurve, die in einem anderen Token notiert ist: Reserven passen nicht zur SOL-Kurve
        self.assertIsNone(decode_trade_log(trade_line(18_144_000_000, 1_061_680_606_000_000), 1.0))
        self.assertIsNone(decode_trade_log(trade_line(0, 426_936_040_067_006), 1.0))


if __name__ == "__main__":
    unittest.main()
