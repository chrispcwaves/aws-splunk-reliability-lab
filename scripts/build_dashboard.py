"""Embed a JSON report in the standalone dashboard (no external scripts)."""
import argparse
import json
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report",default="data/report.json")
    p.add_argument("--output",default="index.html")
    a=p.parse_args()
    report=json.loads(Path(a.report).read_text())
    template=(Path(__file__).resolve().parent.parent/"dashboard.template.html").read_text()
    # Escape HTML parser boundaries even if a run ID contains markup.
    payload=json.dumps(report,separators=(",",":")).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    Path(a.output).write_text(template.replace("__REPORT_JSON__",payload),encoding="utf-8")

if __name__=="__main__":
    main()
