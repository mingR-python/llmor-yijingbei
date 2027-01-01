"""Summarise a competition result directory into one comparable row.

Reads result.json for status/utility and the final trace score for weighted
metrics. Read-only: no simulation is started.
"""
import gzip
import json
import sys
from pathlib import Path


def final_score(trace_path):
    last = None
    with gzip.open(trace_path, "rt", encoding="utf-8") as f:
        for line in f:
            last = json.loads(line)
    return last


def summarise(directory):
    directory = Path(directory)
    result = json.loads((directory / "result.json").read_text(encoding="utf-8"))
    row = {"dir": directory.name, "status": result.get("status"),
           "utility": result.get("utility"), "seed": result.get("seed"),
           "task_success": result.get("task_success")}
    trace = directory / "trace.jsonl.gz"
    if trace.exists():
        last = final_score(trace)
        row["terminal"] = (last.get("terminal") or {}).get("rule_id")
        row["final_tick"] = last.get("tick")
        metrics = {m["metric_id"]: (m["value"], m["weight"])
                   for m in (last.get("score") or {}).get("metrics", [])}
        for key, short in (("metric.facilities", "fac"),
                           ("metric.neutralization", "neut"),
                           ("metric.intercept_timeliness", "tim"),
                           ("metric.ammunition_efficiency", "ammo"),
                           ("metric.survival", "surv"),
                           ("metric.protection", "prot")):
            if key in metrics:
                row[short] = metrics[key][0]
        row["positives"] = sorted(k for k, v in metrics.items() if v[1] > 0 and v[0] and v[0] > 0)
    return row


def main():
    for directory in sys.argv[1:]:
        row = summarise(directory)
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
