"""Exercise a running lab API. Only loopback addresses are accepted."""
import argparse
import concurrent.futures
import json
import time
import uuid
from collections import Counter
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

PHASES = [("normal", 24, 4), ("dependency", 24, 4), ("latency", 24, 4),
          ("bug", 24, 4), ("traffic", 60, 20), ("normal", 24, 4)]

def validate_url(url):
    parts = urlsplit(url)
    if parts.scheme != "http" or parts.hostname not in {"localhost", "127.0.0.1", "::1"} or parts.username or parts.password or parts.query or parts.fragment or parts.path not in ("", "/"):
        raise ValueError("Use a loopback HTTP URL, e.g. http://127.0.0.1:8088")
    return url.rstrip("/")

def perform(url, scenario, run_id, i):
    item_id = 101 + i % 3
    req = Request(f"{url}/api/inventory/{item_id}",
                  headers={"X-Lab-Scenario": scenario, "X-Lab-Run": run_id})
    try:
        with urlopen(req, timeout=8) as response:
            response.read()
            return response.status
    except HTTPError as exc:
        exc.close()
        return exc.code
    except URLError as exc:
        raise RuntimeError(f"Lab API unreachable: {exc.reason}") from exc

def exercise(url, scenario, count, rate, run_id):
    started = time.monotonic()
    futures = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        for i in range(count):
            due = started + i / rate
            time.sleep(max(0, due - time.monotonic()))
            futures.append(pool.submit(perform, url, scenario, run_id, i))
        results = Counter(f.result() for f in futures)
    return dict(sorted(results.items()))

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url", default="http://127.0.0.1:8088")
    p.add_argument("--mode", choices=["all", "normal", "dependency", "latency", "bug", "traffic"], default="all")
    p.add_argument("--count", type=int, default=24)
    p.add_argument("--rate", type=float, default=4)
    p.add_argument("--run-id", default=None)
    args = p.parse_args()
    if not 1 <= args.count <= 600 or not 0.5 <= args.rate <= 25:
        p.error("count must be 1–600 and rate 0.5–25 requests/sec")
    try:
        url = validate_url(args.url)
    except ValueError as e:
        p.error(str(e))
    root_id = args.run_id or uuid.uuid4().hex[:12]
    phases = PHASES if args.mode == "all" else [(args.mode, args.count, args.rate)]
    for index, (scenario, count, rate) in enumerate(phases, 1):
        run_id = f"{root_id}-{index:02d}-{scenario}"
        print(json.dumps({"run_id": run_id, "scenario": scenario, "status": exercise(url, scenario, count, rate, run_id)}), flush=True)

if __name__ == "__main__":
    main()
