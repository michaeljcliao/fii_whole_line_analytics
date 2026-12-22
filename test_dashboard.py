import gzip
import unittest
from unittest.mock import patch

import pandas as pd

from app import app, _responses
from data_loader import normalize_machine
from test_app import frame


class DashboardTests(unittest.TestCase):
    def setUp(self):
        _responses.clear()
        self.client = app.test_client()
        self.query = dict(machines=["bot_printer"], start="2026-08-17 06:59",
                          end="2026-08-17 10:00:03")
        self.line = frame("bot_printer", [(0, 6, "RUNNING"), (6, 10, "ERROR"),
                                          (10860, 10863, "RUNNING")])

    def test_overview_and_zoom(self):
        with patch("app.read_line", return_value=(self.line, [])):
            d = self.client.post("/api/timeline", json=self.query).json
            self.assertEqual(d["bucket_seconds"], 10)
            self.assertEqual(d["counts"][0]["running"], 0.6)
            self.assertEqual(d["counts"][1]["unknown"], 1)
            self.assertEqual(d["counts"][-1]["running"], 1)
            self.assertEqual(len(d["intervals"]), 2)
            self.assertAlmostEqual(d["summary"]["running_pct"], 900 / 13)
            zoom = dict(self.query, end="2026-08-17T12:00:00Z")
            detail = self.client.post("/api/timeline", json=zoom).json
            self.assertEqual(detail["bucket_seconds"], 0)
            self.assertEqual(detail["intervals"][1]["state"], "ERROR")

    def test_invalidation_and_compression(self):
        with patch("app.signature", side_effect=[1, 1, 2]), patch(
            "app.read_line", return_value=(self.line, [])
        ) as read:
            raw = self.client.post("/api/timeline", json=self.query)
            packed = self.client.post("/api/timeline", json=self.query,
                                      headers={"Accept-Encoding": "gzip"})
            self.assertEqual(gzip.decompress(packed.data), raw.data)
            self.assertEqual(read.call_count, 1)
            self.client.post("/api/timeline", json=self.query)
            self.assertEqual(read.call_count, 2)

    def test_fixed_zone(self):
        data = pd.DataFrame(dict(start=["2026-01-01 12:00", "2026-07-01 12:00"],
                                 end=["2026-01-01 12:01", "2026-07-01 12:01"],
                                 state=["ERROR", None]))
        result = normalize_machine(data, "test", "America/Chicago")
        self.assertEqual(result.start_time.dt.hour.tolist(), [18, 17])
        self.assertEqual(result.state.tolist(), ["ERROR", "UNKNOWN"])
        data.loc[0, "start"] = "2026-11-01 01:30"
        with self.assertRaisesRegex(ValueError, "invalid start_time"):
            normalize_machine(data, "test", "America/Chicago")
