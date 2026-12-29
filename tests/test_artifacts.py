import json
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from pathlib import Path
from scripts.analyze import read_events, summarize
from scripts.publish_cloudwatch import batches

ROOT = Path(__file__).resolve().parent.parent

class ArtifactTests(unittest.TestCase):
    def test_recorded_sample_matches_report(self):
        events = read_events(ROOT / "data/sample-events.jsonl")
        report = json.loads((ROOT / "data/report.json").read_text())
        self.assertEqual(summarize(events), report)
        self.assertEqual(len(events), 360)
        self.assertEqual(report["total"]["requests"], 180)
        self.assertEqual(report["total"]["errors"], 16)
        self.assertEqual(report["total"]["correlated"], 180)
        self.assertEqual(report["phases"][-1]["errors"], 0)

    def test_optional_configs_parse(self):
        dashboard = ET.parse(ROOT / "splunk/dashboard.xml")
        self.assertEqual(dashboard.getroot().tag, "form")
        cloud = json.loads((ROOT / "aws/cloudwatch.json").read_text())
        self.assertEqual(len([r for r in cloud["Resources"].values() if r["Type"] == "AWS::Logs::MetricFilter"]), 4)

    def test_upload_batch_and_rejection(self):
        now = datetime.now(timezone.utc)
        ev = {"timestamp": now.isoformat(), "synthetic":True, "service":"inventory-api"}
        self.assertEqual(len(list(batches([ev], now))[0]), 1)
        with self.assertRaises(ValueError):
            list(batches([{**ev, "synthetic": False}], now))
        with self.assertRaises(ValueError):
            list(batches([{**ev, "timestamp": (now-timedelta(hours=2)).isoformat()}], now))

if __name__ == "__main__":
    unittest.main()
