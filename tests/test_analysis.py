import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from scripts.fetch_data import fetch_fred_series
from scripts.process_data import merge_monthly_series
from supply_chain.queueing import simulate_sorter


class AnalysisTests(unittest.TestCase):
    def test_fred_column_names_and_missing_values(self):
        for column in ("DATE", "observation_date"):
            response = Mock(text=f"{column},EXAMPLE\n2025-01-01,1.5\n2025-02-01,.\n")
            with patch("scripts.fetch_data.requests.get", return_value=response):
                frame = fetch_fred_series("EXAMPLE")
                self.assertEqual(frame["EXAMPLE"].tolist(), [1.5])

    def test_month_start_and_end_align(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "a.csv").write_text("date,a\n2025-01-01,1\n")
            (root / "b.csv").write_text("date,b\n2025-01-31,2\n")
            result = merge_monthly_series(root / "a.csv", root / "b.csv", root / "out.csv")
            self.assertEqual(len(result), 1)
            (root / "b.csv").write_text("date,b\n2025-01-01,2\n2025-01-31,3\n")
            with self.assertRaises(ValueError):
                merge_monthly_series(root / "a.csv", root / "b.csv", root / "out.csv")

    def test_queue_horizon_and_utilization(self):
        light = simulate_sorter(1, 10, 2, duration_min=100)
        heavy = simulate_sorter(20, 1, 1, duration_min=100)
        self.assertLess(light["utilization_pct"], 20)
        self.assertGreater(heavy["max_queue_depth"], 1)
        self.assertLess(heavy["processed"], heavy["arrivals"])
        self.assertLessEqual(heavy["utilization_pct"], 100)
        self.assertEqual(light, simulate_sorter(1, 10, 2, duration_min=100))

    def test_queue_rejects_invalid_inputs(self):
        with self.assertRaises(ValueError):
            simulate_sorter(1, 1, 0)
