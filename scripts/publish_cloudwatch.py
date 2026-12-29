"""Optional upload of recent synthetic JSONL events to an existing CloudWatch log group."""
import argparse
import json
import subprocess
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from scripts.analyze import read_events

def batches(events, now=None):
    now = now or datetime.now(timezone.utc)
    records = []
    for event in events:
        if event.get("synthetic") is not True or event.get("service") != "inventory-api":
            raise ValueError("Only synthetic inventory lab events are accepted")
        dt = datetime.fromisoformat(event["timestamp"])
        if dt.tzinfo is None or abs((now - dt).total_seconds()) > 1800:
            raise ValueError("Events must be fresh (within 30 minutes); rerun the scenario")
        records.append({"timestamp": int(dt.timestamp()*1000), "message": json.dumps(event,separators=(",",":"))})
    records.sort(key=lambda r:r["timestamp"])
    batch, size = [], 0
    for r in records:
        n = len(r["message"].encode()) + 26
        if n > 1_048_576:
            raise ValueError("Event too large")
        if batch and (size+n>1_048_576 or len(batch)>=10_000):
            yield batch
            batch, size = [], 0
        batch.append(r)
        size += n
    if batch:
        yield batch

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--log",default="runtime/events.jsonl")
    p.add_argument("--log-group",required=True)
    p.add_argument("--region",required=True)
    p.add_argument("--run-prefix",required=True)
    p.add_argument("--execute",action="store_true",help="Actually send events, which may incur charges")
    a=p.parse_args()
    if not a.log_group.startswith("/portfolio/"):
        p.error("Use the lab's /portfolio/ CloudWatch log group")
    events=[e for e in read_events(a.log) if e["run_id"].startswith(a.run_prefix)]
    payloads=list(batches(events))
    if not payloads:
        p.error("No matching events")
    print(f"{sum(map(len,payloads))} events in {len(payloads)} batches; destination {a.log_group} in {a.region}")
    if not a.execute:
        print("Dry run only. Nothing sent.")
        return
    stream="lab-"+uuid.uuid4().hex
    base=["aws","logs","--region",a.region,"--no-cli-pager"]
    subprocess.run(base+["create-log-stream","--log-group-name",a.log_group,"--log-stream-name",stream],check=True)
    with tempfile.TemporaryDirectory() as tmp:
        for i,payload in enumerate(payloads):
            file=Path(tmp)/f"{i}.json"
            file.write_text(json.dumps(payload),encoding="utf-8")
            result=subprocess.run(base+["put-log-events","--log-group-name",a.log_group,"--log-stream-name",stream,"--log-events",f"file://{file}","--output","json"],check=True,capture_output=True,text=True)
            if json.loads(result.stdout).get("rejectedLogEventsInfo"):
                raise RuntimeError("CloudWatch rejected some events; inspect stream before retrying")
    print(f"Uploaded: {stream}. Do not upload the same run again; duplicates inflate metrics.")

if __name__=="__main__":
    main()
