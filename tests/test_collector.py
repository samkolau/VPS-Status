import importlib.util
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "collector" / "collector.py"
SPEC = importlib.util.spec_from_file_location("vps_status_collector", MODULE_PATH)
collector = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(collector)


class CollectorTests(unittest.TestCase):
    def test_cpu_usage(self):
        previous = {"total": 1000, "idle": 700}
        current = {"total": 1200, "idle": 820}
        result = collector.cpu_usage(previous, current)
        self.assertEqual(result["status"], "ok")
        self.assertAlmostEqual(result["value"], 40.0)

    def test_cpu_first_sample_is_warming_up(self):
        result = collector.cpu_usage(None, {"total": 100, "idle": 80})
        self.assertIsNone(result["value"])
        self.assertEqual(result["status"], "warming_up")

    def test_cpu_counter_reset(self):
        result = collector.cpu_usage({"total": 200, "idle": 100}, {"total": 100, "idle": 50})
        self.assertEqual(result["status"], "counter_reset")

    def test_rate_calculation(self):
        previous = {
            "interface": "eth0",
            "network": {"rx_bytes": 1000, "tx_bytes": 2000},
        }
        current = {
            "rx_bytes": 6000, "tx_bytes": 12000,
            "rx_packets": 1, "tx_packets": 1,
            "rx_errors": 0, "tx_errors": 0,
            "rx_dropped": 0, "tx_dropped": 0,
        }
        result = collector.read_network("eth0", current, previous, 5.0)
        self.assertEqual(result["rates"]["rx_mbps"], 0.008)
        self.assertEqual(result["rates"]["tx_mbps"], 0.016)

    def test_rate_counter_reset(self):
        previous = {"interface": "eth0", "network": {"rx_bytes": 500, "tx_bytes": 500}}
        current = {"rx_bytes": 10, "tx_bytes": 20}
        result = collector.read_network("eth0", current, previous, 5.0)
        self.assertEqual(result["rates"]["status"], "counter_reset")


if __name__ == "__main__":
    unittest.main()
