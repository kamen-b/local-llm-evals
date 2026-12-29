#!/usr/bin/env python3
"""Repeatable thermal baseline: idle -> sustained generation load -> recovery.

Needs a running llama-server with a model that fits fully in VRAM
(Qwen3.5-4B), so the GPU is the bottleneck and results are comparable before/after cleaning.

  python3 -I thermal_baseline.py --label pre-cleaning --note "desk, rear raised, room ~22C"
  python3 -I thermal_baseline.py --label pre-cleaning-cpu8 --cpu-threads 8   # GPU + CPU together

Writes results/thermal/<timestamp>-<label>/{samples.csv,requests.csv,summary.json}.
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import thermal  # noqa: E402
from harness import Client  # noqa: E402

PROMPT = ("Write a long, detailed technical essay about the history of computer networking, "
          "from ARPANET to modern data centres. Keep going; do not conclude.")


def med(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 1) if xs else None


def mean(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 1) if xs else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", default="baseline")
    ap.add_argument("--note", default="", help="free text: surface, room temperature, etc.")
    ap.add_argument("--idle", type=int, default=60, help="idle seconds before load")
    ap.add_argument("--load", type=int, default=300, help="sustained load seconds")
    ap.add_argument("--recovery", type=int, default=120, help="seconds observed after load")
    ap.add_argument("--start-temp", type=float, default=55.0, help="wait until GPU <= this before starting")
    ap.add_argument("--tokens", type=int, default=256, help="tokens per request (fixed length via ignore_eos)")
    ap.add_argument("--cpu-threads", type=int, default=0, help="busy-loop CPU processes during load")
    ap.add_argument("--url", default="http://127.0.0.1:8080")
    a = ap.parse_args()

    client = Client(a.url)
    model = Path(client.props().get("model_path", "?")).stem
    env = thermal.environment()
    out = HERE / "results" / "thermal" / f"{datetime.now():%Y%m%d-%H%M%S}-{a.label}"
    out.mkdir(parents=True)
    print(f"model={model} env={env}\nresults -> {out}")

    print(f"waiting for GPU <= {a.start_temp:.0f} C ...")
    start_temp = thermal.wait_cool(a.start_temp, timeout_s=900)

    tele = thermal.Sampler(1.0); tele.start()
    t_idle = time.time()
    print(f"[idle] {a.idle}s"); time.sleep(a.idle)

    hogs = [subprocess.Popen([sys.executable, "-c", "while True: pass"]) for _ in range(a.cpu_threads)]
    t_load = time.time(); reqs = []
    print(f"[load] {a.load}s, {a.tokens} tokens/request, cpu_threads={a.cpu_threads}")
    try:
        while time.time() - t_load < a.load:
            t0 = time.time()
            r, wall = client.chat({"messages": [{"role": "user", "content": PROMPT}], "max_tokens": a.tokens,
                                   "ignore_eos": True, "temperature": 0.7,
                                   "chat_template_kwargs": {"enable_thinking": False}})
            tps = r.get("timings", {}).get("predicted_per_second")
            w = tele.window(t0, time.time())
            reqs.append({"t": round(t0 - t_load, 1), "tg_tps": round(tps or 0, 1), "wall_s": round(wall, 2), **{
                k: w.get(k) for k in ("gpu_temp_max", "gpu_clock_min", "cpu_pkg_temp_max", "throttled")}})
            if len(reqs) % 5 == 1:
                s = tele.samples[-1]
                print(f"  t={reqs[-1]['t']:5.0f}s  {reqs[-1]['tg_tps']:5.1f} tok/s  GPU {s.get('gpu_temp')}C "
                      f"{s.get('gpu_clock')}MHz {s.get('gpu_power')}W  CPU {s.get('cpu_pkg_temp')}C  "
                      f"fans {s.get('fan1_rpm')}/{s.get('fan2_rpm')}  {s.get('reasons')}", flush=True)
    finally:
        for h in hogs:
            h.terminate()
    t_rec = time.time()
    print(f"[recovery] {a.recovery}s"); time.sleep(a.recovery)
    tele.stop(); t_end = time.time()

    S = tele.samples
    idle = [s for s in S if t_idle <= s["t"] < t_load]
    load = [s for s in S if t_load <= s["t"] < t_rec]
    rec = [s for s in S if t_rec <= s["t"] <= t_end]
    last60 = [s for s in load if s["t"] >= t_rec - 60]
    first_thr = next((round(s["t"] - t_load, 1) for s in load if s.get("throttled")), None)
    early = [r["tg_tps"] for r in reqs if r["t"] < 30]
    late = [r["tg_tps"] for r in reqs if r["t"] >= a.load - 60]
    to60 = next((round(s["t"] - t_rec, 1) for s in rec if (s.get("gpu_temp") or 99) <= 60), None)

    summary = {
        "label": a.label, "note": a.note, "model": model, "environment": env, "cpu_threads": a.cpu_threads,
        "start_gpu_temp": start_temp, "timestamp": datetime.now().isoformat(timespec="seconds"),
        "idle": {"gpu_temp": mean([s.get("gpu_temp") for s in idle]), "cpu_temp": mean([s.get("cpu_pkg_temp") for s in idle]),
                 "gpu_power": mean([s.get("gpu_power") for s in idle]), "fan1_rpm": mean([s.get("fan1_rpm") for s in idle])},
        "load": {"requests": len(reqs),
                 "tg_tps_first_30s": med(early), "tg_tps_last_60s": med(late),
                 "tg_drop_pct": round(100 * (1 - med(late) / med(early)), 1) if early and late else None,
                 "first_throttle_s": first_thr,
                 "throttled_pct_of_samples": round(100 * sum(bool(s.get("throttled")) for s in load) / max(1, len(load)), 1),
                 "gpu_temp_max": max((s.get("gpu_temp") or 0) for s in load),
                 "cpu_temp_max": max((s.get("cpu_pkg_temp") or 0) for s in load),
                 "last60_gpu_clock": mean([s.get("gpu_clock") for s in last60]),
                 "last60_gpu_power": mean([s.get("gpu_power") for s in last60]),
                 "last60_gpu_temp": mean([s.get("gpu_temp") for s in last60]),
                 "fan_rpm_max": max(max(s.get("fan1_rpm") or 0, s.get("fan2_rpm") or 0) for s in load)},
        "recovery": {"gpu_temp_end": rec[-1].get("gpu_temp") if rec else None, "seconds_to_60C": to60},
    }
    with open(out / "samples.csv", "w", newline="") as f:
        keys = sorted({k for s in S for k in s})
        w = csv.DictWriter(f, keys); w.writeheader(); w.writerows(S)
    with open(out / "requests.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(reqs[0])); w.writeheader(); w.writerows(reqs)
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    print("\n" + json.dumps(summary, indent=1))
    print(f"\nresults: {out}")


if __name__ == "__main__":
    main()
