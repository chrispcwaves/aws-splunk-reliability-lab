import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import create_app
from scripts.analyze import read_events, summarize, percentile95
from scripts.run_scenarios import validate_url

class LabTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.log = root / "events.jsonl"
        self.client = TestClient(create_app(f"sqlite:///{root / 'db.sqlite'}", self.log))
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def request(self, item, scenario="normal"):
        return self.client.get(f"/api/inventory/{item}", headers={"X-Lab-Scenario": scenario, "X-Lab-Run":"test"})

    def test_health_and_readiness(self):
        self.assertEqual(self.client.get("/health").json()["status"], "ok")
        self.assertEqual(self.client.get("/ready").json()["status"], "ready")

    def test_normal_lookup(self):
        r = self.request(101)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["quantity"], 36)
        self.assertEqual(len(r.headers["x-trace-id"]), 32)

    def test_dependency_failure_and_recovery(self):
        self.assertEqual(self.request(101, "dependency").status_code, 503)
        self.assertEqual(self.request(102, "dependency").status_code, 200)
        self.assertEqual(self.request(101).status_code, 200)

    def test_serialization_bug_and_recovery(self):
        self.assertEqual(self.request(102, "bug").status_code, 500)
        self.assertEqual(self.request(101, "bug").status_code, 200)
        self.assertEqual(self.request(102).status_code, 200)

    def test_latency_injection(self):
        self.assertEqual(self.request(101, "latency").status_code, 200)
        s = summarize(read_events(self.log))
        self.assertGreaterEqual(s["total"]["db_p95_ms"], 400)
        self.assertEqual(s["total"]["errors"], 0)

    def test_correlation_and_metrics(self):
        self.request(101, "dependency")
        self.request(102, "bug")
        self.request(103)
        s = summarize(read_events(self.log))
        self.assertEqual(s["total"]["requests"], 3)
        self.assertEqual(s["total"]["errors"], 2)
        self.assertEqual(s["total"]["error_pct"], 66.67)
        self.assertEqual(s["total"]["correlated"], 3)
        self.assertEqual(s["total"]["root_causes"], {"injected_dependency_failure":1,"serialization_bug":1})
        self.assertEqual([e["dependency_outcome"] for e in s["evidence"]], ["error","ok","ok"])

    def test_not_found_and_bad_scenario(self):
        self.assertEqual(self.request(999).status_code, 404)
        self.assertEqual(self.request(101, "invalid").status_code, 400)
        self.assertEqual(summarize(read_events(self.log))["total"]["errors"], 0)

class HelperTests(unittest.TestCase):
    def test_percentile(self):
        self.assertEqual(percentile95(list(range(1, 101))), 95)
        self.assertIsNone(percentile95([]))

    def test_loopback_only(self):
        self.assertEqual(validate_url("http://localhost:8088/"), "http://localhost:8088")
        for url in ("https://example.org", "http://example.org", "http://localhost@evil.test", "http://localhost/path"):
            with self.assertRaises(ValueError):
                validate_url(url)

if __name__ == "__main__":
    unittest.main()
