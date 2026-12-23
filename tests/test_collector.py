import importlib.util
import unittest
from datetime import datetime, timedelta, timezone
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


    def test_monthly_traffic_accumulates_both_directions(self):
        local_now = datetime(2026, 12, 23, 12, tzinfo=timezone(timedelta(hours=8)))
        state = {}
        first = collector.update_monthly_traffic(
            state, "eth0", {"rx_bytes": 1000, "tx_bytes": 2000}, local_now
        )
        self.assertEqual(first["rx_bytes"], 0)
        self.assertEqual(first["tx_bytes"], 0)

        state = {"monthly_traffic": first}
        second = collector.update_monthly_traffic(
            state, "eth0", {"rx_bytes": 1600, "tx_bytes": 2900}, local_now
        )
        self.assertEqual(second["rx_bytes"], 600)
        self.assertEqual(second["tx_bytes"], 900)

    def test_monthly_traffic_survives_restart_state_reload(self):
        local_now = datetime(2026, 12, 23, 12, tzinfo=timezone.utc)
        saved_state = {
            "monthly_traffic": {
                "month": "2026-12",
                "interface": "eth0",
                "rx_bytes": 12345,
                "tx_bytes": 67890,
                "last_counters": {"rx_bytes": 5000, "tx_bytes": 9000},
            }
        }
        resumed = collector.update_monthly_traffic(
            saved_state, "eth0", {"rx_bytes": 5500, "tx_bytes": 9800}, local_now
        )
        self.assertEqual(resumed["rx_bytes"], 12845)
        self.assertEqual(resumed["tx_bytes"], 68690)

    def test_monthly_traffic_rolls_over_at_local_month_boundary(self):
        local_now = datetime(2027, 1, 1, 0, 0, tzinfo=timezone(timedelta(hours=9)))
        state = {
            "monthly_traffic": {
                "month": "2026-12",
                "interface": "eth0",
                "rx_bytes": 12345,
                "tx_bytes": 67890,
                "last_counters": {"rx_bytes": 5000, "tx_bytes": 9000},
            }
        }
        current = collector.update_monthly_traffic(
            state, "eth0", {"rx_bytes": 7000, "tx_bytes": 12000}, local_now
        )
        self.assertEqual(current["month"], "2027-01")
        self.assertEqual(current["rx_bytes"], 0)
        self.assertEqual(current["tx_bytes"], 0)
        self.assertEqual(current["last_counters"]["rx_bytes"], 7000)

    def test_monthly_traffic_counter_reset_does_not_erase_totals(self):
        local_now = datetime(2026, 12, 23, 12, tzinfo=timezone.utc)
        state = {
            "monthly_traffic": {
                "month": "2026-12",
                "interface": "eth0",
                "rx_bytes": 10000,
                "tx_bytes": 20000,
                "last_counters": {"rx_bytes": 5000, "tx_bytes": 9000},
            }
        }
        reset = collector.update_monthly_traffic(
            state, "eth0", {"rx_bytes": 100, "tx_bytes": 200}, local_now
        )
        self.assertEqual(reset["rx_bytes"], 10000)
        self.assertEqual(reset["tx_bytes"], 20000)

        resumed = collector.update_monthly_traffic(
            {"monthly_traffic": reset},
            "eth0",
            {"rx_bytes": 600, "tx_bytes": 900},
            local_now,
        )
        self.assertEqual(resumed["rx_bytes"], 10500)
        self.assertEqual(resumed["tx_bytes"], 20700)

    def test_monthly_traffic_upgrade_starts_from_baseline(self):
        local_now = datetime(2026, 12, 23, 12, tzinfo=timezone.utc)
        migrated = collector.update_monthly_traffic(
            {"network": {"rx_bytes": 9000000, "tx_bytes": 8000000}},
            "eth0",
            {"rx_bytes": 9000000, "tx_bytes": 8000000},
            local_now,
        )
        self.assertEqual(migrated["rx_bytes"], 0)
        self.assertEqual(migrated["tx_bytes"], 0)



if __name__ == "__main__":
    unittest.main()
