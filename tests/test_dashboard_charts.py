import sys
from pathlib import Path
import unittest

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dashboard"))
import charts as C  # noqa: E402


class DashboardChartsTests(unittest.TestCase):
    def _sample_tickers(self):
        return pd.DataFrame(
            [
                {"symbol": "BTCUSDT", "current_price": 45000.0, "chg": 2.45, "volume_quote_24h": 1.9e9, "volume_rank": 1},
                {"symbol": "ETHUSDT", "current_price": 2500.0, "chg": -1.15, "volume_quote_24h": 5.2e8, "volume_rank": 2},
                {"symbol": "USDCUSDT", "current_price": 1.0, "chg": 0.0, "volume_quote_24h": 2.0e9, "volume_rank": 3},
                {"symbol": "ALTUSDT", "current_price": 0.52, "chg": 14.5, "volume_quote_24h": 4.5e7, "volume_rank": 4},
                {"symbol": "DUMPUSDT", "current_price": 0.12, "chg": -12.3, "volume_quote_24h": 3.0e7, "volume_rank": 5},
            ]
        )

    def _sample_history(self):
        return pd.DataFrame(
            [
                {
                    "batch_id": "b1",
                    "ingested_at": pd.Timestamp("2026-12-16T01:00:00Z"),
                    "current_price": 44500.0,
                    "chg": -1.2,
                    "volume_quote_24h": 1.7e9,
                },
                {
                    "batch_id": "b2",
                    "ingested_at": pd.Timestamp("2026-12-16T02:00:00Z"),
                    "current_price": 44900.0,
                    "chg": 0.8,
                    "volume_quote_24h": 1.8e9,
                },
            ]
        )

    def test_palettes_and_formatters(self):
        for scheme in C.SCHEMES:
            for mode in ("light", "dark"):
                p = C.palette(scheme, mode)
                self.assertIn("up", p)
                self.assertIn("down", p)
                self.assertIn("flat", p)
                self.assertIn("line", p)

        self.assertEqual(C.arrow_pct(2.5), "▲ +2.50%")
        self.assertEqual(C.arrow_pct(-1.2), "▼ -1.20%")
        self.assertEqual(C.arrow_pct(0.0), "– 0.00%")
        self.assertEqual(C.compact(1.95e9), "1.95B")
        self.assertEqual(C.compact(515.06e6), "515.06M")
        self.assertEqual(C.price_txt(44831.61), "44,831.61")

    def test_snapshot_charts_produce_valid_specs(self):
        p = C.palette("Xanh lá – Đỏ", "light")
        df = self._sample_tickers()
        for chart in (C.histogram(df, p), C.movers(df, p), C.top_volume(df, p)):
            spec = chart.to_dict()
            self.assertIn("$schema", spec)

    def test_history_charts_and_empty_guards(self):
        p = C.palette("Xanh dương – Đỏ (an toàn mù màu)", "dark")
        hist = self._sample_history()
        self.assertIn("$schema", C.symbol_history_price(hist, p).to_dict())
        self.assertIn("$schema", C.symbol_history_change(hist, p).to_dict())

        empty_df = pd.DataFrame(columns=["symbol", "current_price", "chg", "volume_quote_24h", "volume_rank", "ingested_at"])
        for chart in (
            C.histogram(empty_df, p),
            C.movers(empty_df, p),
            C.top_volume(empty_df, p),
            C.symbol_history_price(empty_df, p),
            C.symbol_history_change(empty_df, p),
        ):
            self.assertIn("$schema", chart.to_dict())


if __name__ == "__main__":
    unittest.main()
