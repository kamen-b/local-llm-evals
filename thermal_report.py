#!/usr/bin/env python3
"""Print a thermal_baseline result: summary plus a timeline every N seconds.

  python3 -I thermal_report.py results/thermal/<run-dir> [--every 20]
"""
import argparse
import csv
import json
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("run", nargs="+")
ap.add_argument("--every", type=int, default=20)
a = ap.parse_args()

for run in a.run:
    d = Path(run)
    s = json.loads((d / "summary.json").read_text())
    print(f"#### {s['label']}  ({s['timestamp']}, cpu_threads={s['cpu_threads']}, {s['environment']})")
    print(json.dumps({k: s[k] for k in ("start_gpu_temp", "idle", "load", "recovery")}, indent=1))
    rows = list(csv.DictReader(open(d / "samples.csv")))
    t0 = float(rows[0]["t"])
    print("\n  time  GPU C  clock MHz  power W  CPU C  fan1 rpm  reasons")
    for r in rows[:: a.every]:
        print(f"{float(r['t']) - t0:5.0f}s {r['gpu_temp']:>6} {r['gpu_clock']:>10} {r['gpu_power']:>8} "
              f"{r['cpu_pkg_temp']:>6} {r.get('fan1_rpm', ''):>9}  {r['reasons']}")
    print()
