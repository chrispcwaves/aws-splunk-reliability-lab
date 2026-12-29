"""Compute evidence-aware metrics from real lab JSON lines; no external packages."""
import argparse
import json
import math
from collections import Counter
from pathlib import Path

def read_events(path):
    events = []
    with open(path, encoding="utf-8") as f:
        for line_number, line in enumerate(f, 1):
            if line.strip():
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    raise ValueError(f"Invalid JSON on line {line_number}") from exc
    return events

def percentile95(values):
    values = sorted(values)
    return round(values[max(0, math.ceil(len(values) * .95) - 1)], 2) if values else None

def summarize(events):
    reqs = [e for e in events if e["event"] == "request"]
    dep = {e["trace_id"]: e for e in events if e["event"] == "dependency"}
    phases = {}
    for e in reqs:
        phases.setdefault(e["run_id"], []).append(e)
    def metrics(rows):
        errors = sum(e["status"] >= 500 for e in rows)
        return {"requests": len(rows), "errors": errors, "error_pct": round(100 * errors / len(rows), 2) if rows else 0,
                "p95_ms": percentile95([e["latency_ms"] for e in rows]),
                "db_p95_ms": percentile95([e["db_ms"] for e in rows]),
                "status": dict(Counter(str(e["status"]) for e in rows)),
                "root_causes": dict(Counter(e["error_type"] for e in rows if e["status"] >= 500)),
                "correlated": sum(e["trace_id"] in dep for e in rows)}
    return {"total": metrics(reqs), "phases": [{"run_id": k, "scenario": v[0]["scenario"], **metrics(v)} for k, v in phases.items()],
            "evidence": [{**e, "dependency_outcome": dep.get(e["trace_id"], {}).get("outcome", "missing")} for e in reqs]}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--log", default="runtime/events.jsonl")
    p.add_argument("--output", default="runtime/report.json")
    p.add_argument("--run-prefix", help="Only include events with this run ID prefix")
    args = p.parse_args()
    events = read_events(args.log)
    if args.run_prefix:
        events = [e for e in events if e["run_id"].startswith(args.run_prefix)]
    report = summarize(events)
    target = Path(args.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "evidence"}, indent=2))

if __name__ == "__main__":
    main()
