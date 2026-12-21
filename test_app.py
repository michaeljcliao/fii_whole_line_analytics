import unittest
from unittest.mock import patch
import pandas as pd
from app import app
from data_loader import normalize_machine


def frame(name, spans):
    data = pd.DataFrame(spans, columns=["start", "end", "state"])
    for col in ["start", "end"]:
        data[col] = pd.Timestamp("2026-08-17 06:59:00") + pd.to_timedelta(
            data[col], unit="s"
        )
    return normalize_machine(
        data, name, "America/Chicago", state_aliases={"INSPECTION": "RUNNING"}
    )


class AnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.line = [
            frame("bot_printer", [(0, 60, "ERROR"), (60, 120, "RUNNING")]),
            frame(
                "bot_spi",
                [
                    (0, 10, "IDLE"),
                    (10, 70, "STARVED"),
                    (70, 100, "INSPECTION"),
                    (100, 110, "UNKNOWN"),
                ],
            ),
        ]

    def call(self, mode, **kwargs):
        q = dict(
            machines=[g.machine.iloc[0] for g in self.line],
            frequency="Daily",
            start="2026-08-17 06:59",
            end="2026-08-17 07:01",
        )
        q.update(kwargs)
        with patch(
            "app.read_line", return_value=(pd.concat(self.line, ignore_index=True), [])
        ):
            r = app.test_client().post("/api/" + mode, json=q)
            self.assertEqual(r.status_code, 200, r.data)
            return r.json

    def test_gaps_and_unknown(self):
        d = self.call("timeline")
        self.assertAlmostEqual(d["summary"]["fully_observed_pct"], 100 * 100 / 120)
        self.assertEqual(d["counts"][-1]["unknown"], 1)
        self.assertEqual(d["intervals"][-2]["state"], "RUNNING")

    def test_shift_split(self):
        for freq in ["Daily", "Weekly", "Monthly"]:
            rows = self.call("performance", frequency=freq)["periods"]
            target = [r for r in rows if r["machine"] == "bot_spi"]
            self.assertEqual(sum(r["observed_seconds"] for r in target), 100)
            self.assertEqual(sum(r["total_wait_seconds"] for r in target), 60)
            self.assertEqual(
                next(r for r in target if r["shift"].startswith("1"))["active_pct"], 75
            )

    def test_impact(self):
        d = self.call("impact")
        self.assertAlmostEqual(d["matrix"][0]["conditional_pct"], 100 * 50 / 60)
        self.assertEqual(d["matrix"][0]["baseline_pct"], 25)
        self.assertEqual(d["selected"][0]["credited_seconds"], 50)
        self.assertEqual(d["selected"][0]["lag_seconds"], 10)
        self.assertEqual(self.call("impact", source="DOWNTIME")["events"], [])

    def test_clipped_onset(self):
        self.assertEqual(
            self.call("impact", start="2026-08-17 06:59:05")["candidates"], []
        )

    def test_tie(self):
        self.line.append(frame("bot_pnp_1_0", [(10, 70, "STARVED")]))
        self.line[1] = frame("bot_spi", [(0, 60, "ERROR")])
        row = self.call("impact")["selected"][0]
        self.assertEqual(row["candidate_count"], 2)
        self.assertEqual(row["credited_seconds"], 0)

    def test_overlap_rejected(self):
        with self.assertRaisesRegex(ValueError, "overlapping"):
            frame("bot_printer", [(0, 40, "ERROR"), (39, 60, "IDLE")])


if __name__ == "__main__":
    unittest.main()
