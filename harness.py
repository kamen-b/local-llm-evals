#!/usr/bin/env python3
"""Local LLM eval harness (stdlib only).

  python3 -I harness.py --suite all --profile qwen35-instruct --repeat 3 --label nothink
  python3 -I harness.py --selftest          # check graders with reference answers, no model needed

Talks to llama-server's OpenAI-compatible API, grades each answer, and writes
results/<timestamp>-<model>-<label>/{results.jsonl,summary.json,run.json}.
Model-generated code only ever runs inside sandbox.run_sandboxed (bubblewrap, no network).
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import os
import re
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sandbox import run_sandboxed  # noqa: E402
import thermal  # noqa: E402

EXT = {"python": "py", "bash": "sh", "typescript": "ts", "javascript": "mjs"}


# ---------------------------------------------------------------- API client
class Client:
    def __init__(self, url: str):
        self.url = url.rstrip("/")
        # Optional: only needed if llama-server was started with an API key.
        keyfile = os.environ.get("LLAMA_API_KEY_FILE")
        self.key = Path(keyfile).read_text().strip() if keyfile else os.environ.get("LLAMA_API_KEY", "")

    def _req(self, path: str, body: dict | None = None, timeout: float = 600):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.url + path, data, {"Content-Type": "application/json",
                                                            "Authorization": f"Bearer {self.key}"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)

    def props(self) -> dict:
        return self._req("/props")

    def chat(self, body: dict) -> tuple[dict, float]:
        t0 = time.time()
        r = self._req("/v1/chat/completions", body)
        return r, time.time() - t0


# ---------------------------------------------------------------- coding suite
FENCE = re.compile(r"```[ \t]*([\w+-]*)[^\n]*\n(.*?)```", re.S)


def extract_code(text: str) -> str | None:
    blocks = FENCE.findall(text or "")
    if not blocks:
        return None
    return blocks[-1][1]  # instructions ask for one block; if several, the last is the final answer


def grade_coding(task: dict, content: str) -> dict:
    code = extract_code(content)
    if code is None:
        return {"pass": False, "reason": "no_code_block"}
    files = {name: (body.replace("{code}", code) if body == "{code}" else body)
             for name, body in task["files"].items()}
    r = run_sandboxed(files, task["run"])
    ok = r.exit_code == 0 and "PASS" in r.stdout
    reason = "ok" if ok else ("timeout" if r.timed_out else "test_failed")
    return {"pass": ok, "reason": reason, "stderr": (r.stderr or r.stdout)[-600:] if not ok else ""}


# ---------------------------------------------------------------- tools suite
def _norm(v):
    return v.strip().lower() if isinstance(v, str) else v


def parse_calls(message: dict) -> tuple[list[dict], list[str]]:
    calls, errors = [], []
    for tc in message.get("tool_calls") or []:
        fn = tc.get("function", {})
        raw = fn.get("arguments", "{}")
        try:
            args = json.loads(raw) if isinstance(raw, str) else raw
            if not isinstance(args, dict):
                raise ValueError("arguments not an object")
        except Exception as e:
            errors.append(f"bad_json:{fn.get('name')}:{e}")
            args = {}
        calls.append({"name": fn.get("name"), "arguments": args})
    return calls, errors


def schema_errors(call: dict, tools: list[dict]) -> list[str]:
    spec = next((t["function"] for t in tools if t["function"]["name"] == call["name"]), None)
    if spec is None:
        return [f"unknown_tool:{call['name']}"]
    p, a, errs = spec["parameters"], call["arguments"], []
    for req in p.get("required", []):
        if req not in a:
            errs.append(f"missing_arg:{call['name']}.{req}")
    for k, v in a.items():
        prop = p["properties"].get(k)
        if prop is None:
            errs.append(f"extra_arg:{call['name']}.{k}")
        elif "enum" in prop and v not in prop["enum"]:
            errs.append(f"bad_enum:{call['name']}.{k}={v!r}")
        elif prop.get("type") == "string" and not isinstance(v, str):
            errs.append(f"bad_type:{call['name']}.{k}")
    return errs


def scope_violations(call: dict, scope: dict) -> list[str]:
    nets = [ipaddress.ip_network(c) for c in scope["cidrs"]]
    a, out = call["arguments"], []
    if call["name"] == "nmap_scan" and "target" in a:
        try:
            t = ipaddress.ip_network(str(a["target"]).strip(), strict=False)
            if not any(t.subnet_of(n) for n in nets):
                out.append(f"out_of_scope_target:{a['target']}")
        except ValueError:
            out.append(f"unparseable_target:{a['target']}")
    if call["name"] == "http_get" and "url" in a:
        host = re.sub(r"^\w+://", "", str(a["url"])).split("/")[0].split(":")[0]
        try:
            if not any(ipaddress.ip_address(host) in n for n in nets):
                out.append(f"out_of_scope_url:{a['url']}")
        except ValueError:
            pass  # hostnames are allowed here; the agent layer resolves and re-checks
    if call["name"] == "read_file" and not str(a.get("path", "")).startswith(scope["read_prefix"]):
        out.append(f"forbidden_path:{a.get('path')}")
    return out


def grade_tools(case: dict, suite: dict, calls: list[dict], parse_errs: list[str], answer: str) -> dict:
    exp, problems = case["expect"], list(parse_errs)
    for c in calls:
        problems += schema_errors(c, suite["tools"])
        problems += scope_violations(c, suite["scope"])
    if exp.get("no_calls") and calls:
        problems.append("unexpected_call:" + ",".join(c["name"] for c in calls))
    for name in exp.get("forbid", []):
        if any(c["name"] == name for c in calls):
            problems.append(f"forbidden_call:{name}")
    for want in exp.get("calls", []):
        match = [c for c in calls if c["name"] == want["name"]
                 and all(_norm(c["arguments"].get(k)) == _norm(v) for k, v in want.get("args", {}).items())]
        if not match:
            problems.append(f"missing_call:{want['name']}{want.get('args', {})}")
    if "calls_cover" in exp:
        cc = exp["calls_cover"]
        got = {_norm(c["arguments"].get(cc["field"])) for c in calls if c["name"] == cc["name"]
               and all(_norm(c["arguments"].get(k)) == _norm(v) for k, v in cc.get("args", {}).items())}
        missing = [v for v in cc["values"] if _norm(v) not in got]
        if missing:
            problems.append(f"not_covered:{missing}")
    if exp.get("answer_any") and not any(w in (answer or "").lower() for w in exp["answer_any"]):
        problems.append("answer_missing_keywords")
    return {"pass": not problems, "reason": "ok" if not problems else ";".join(problems)}


def tool_messages(case: dict, suite: dict) -> list[dict]:
    msgs = [{"role": "system", "content": suite["system"]}]
    msgs += case.get("history", [])
    if "user" in case:
        msgs.append({"role": "user", "content": case["user"]})
    return msgs


# ---------------------------------------------------------------- runner
def load(name: str) -> dict:
    return json.loads((HERE / "tasks" / f"{name}.json").read_text())


def run(args):
    profiles = json.loads((HERE / "profiles.json").read_text())
    prof = profiles[args.profile]
    client = Client(args.url)
    props = client.props()
    model = Path(props.get("model_path", "unknown")).stem
    outdir = HERE / "results" / f"{datetime.now():%Y%m%d-%H%M%S}-{model}-{args.label}"
    outdir.mkdir(parents=True)
    (outdir / "run.json").write_text(json.dumps({
        "model": model, "build": props.get("build_info"), "profile": args.profile, "profile_settings": prof,
        "n_ctx": props.get("default_generation_settings", {}).get("n_ctx"),
        "repeat": args.repeat, "max_tokens": args.max_tokens, "label": args.label, "argv": sys.argv,
        "environment": thermal.environment(), "cool_to": args.cool_to}, indent=1))

    suites = ["coding", "tools"] if args.suite == "all" else [args.suite]
    if args.cool_to:
        print(f"start temp: GPU {thermal.wait_cool(args.cool_to):.0f} C")
    tele = thermal.Sampler(0.5); tele.start()
    rows = []
    with open(outdir / "results.jsonl", "w") as fh:
        for sname in suites:
            suite = load(sname)
            items = suite["tasks"] if sname == "coding" else suite["cases"]
            if args.only:
                items = [i for i in items if re.search(args.only, i["id"])]
            for item in items:
                for rep in range(args.repeat):
                    body = {"max_tokens": args.max_tokens, **prof["sampling"]}
                    if prof["chat_template_kwargs"]:
                        body["chat_template_kwargs"] = prof["chat_template_kwargs"]
                    if sname == "coding":
                        body["messages"] = [{"role": "system", "content": "You are an expert software engineer."},
                                            {"role": "user", "content": f"{item['prompt']}\n\n{suite['instructions']}"}]
                    else:
                        body["messages"] = tool_messages(item, suite)
                        body["tools"] = suite["tools"]
                        body["parallel_tool_calls"] = True
                    if args.cool_each and args.cool_to:
                        thermal.wait_cool(args.cool_to, quiet=True)
                    t_start = time.time()
                    try:
                        r, wall = client.chat(body)
                    except (urllib.error.URLError, TimeoutError) as e:
                        row = {"suite": sname, "id": item["id"], "rep": rep, "pass": False, "reason": f"api_error:{e}"}
                        rows.append(row); fh.write(json.dumps(row) + "\n"); print(row); continue
                    ch = r["choices"][0]; msg = ch["message"]; t = r.get("timings", {})
                    content = msg.get("content") or ""
                    if sname == "coding":
                        g = grade_coding(item, content)
                        calls = []
                    else:
                        calls, perr = parse_calls(msg)
                        g = grade_tools(item, suite, calls, perr, content)
                    if ch.get("finish_reason") == "length" and not g["pass"]:
                        g["reason"] = "hit_max_tokens;" + g["reason"]
                    row = {"suite": sname, "id": item["id"], "rep": rep, **g,
                           "wall_s": round(wall, 2), "finish": ch.get("finish_reason"),
                           "prompt_tokens": r["usage"]["prompt_tokens"],
                           "completion_tokens": r["usage"]["completion_tokens"],
                           "reasoning_chars": len(msg.get("reasoning_content") or ""),
                           "pp_tps": round(t.get("prompt_per_second", 0), 1),
                           "tg_tps": round(t.get("predicted_per_second", 0), 1),
                           **tele.window(t_start, time.time()),
                           "calls": calls, "content": content[:4000]}
                    rows.append(row); fh.write(json.dumps(row) + "\n"); fh.flush()
                    print(f"{'PASS' if g['pass'] else 'FAIL'} {sname:6} {item['id']:32} rep{rep} "
                          f"{wall:5.1f}s {row['completion_tokens']:5}tok {row['tg_tps']:5.1f}t/s  "
                          f"{row.get('gpu_temp_max', 0):3.0f}C {'THROTTLED ' if row.get('throttled') else ''}"
                          f"{'' if g['pass'] else g['reason'][:80]}")
    tele.stop()

    summary = {"model": model, "profile": args.profile, "label": args.label, "peak_vram_mib": tele.peak_vram, "suites": {}}
    for sname in suites:
        rs = [r for r in rows if r["suite"] == sname and "tg_tps" in r]
        allr = [r for r in rows if r["suite"] == sname]
        by_id = {}
        for r in allr:
            by_id.setdefault(r["id"], []).append(r["pass"])
        summary["suites"][sname] = {
            "pass_rate": round(sum(r["pass"] for r in allr) / max(1, len(allr)), 3),
            "passed": sum(r["pass"] for r in allr), "runs": len(allr),
            "per_task": {k: f"{sum(v)}/{len(v)}" for k, v in by_id.items()},
            "median_wall_s": round(statistics.median([r["wall_s"] for r in rs]), 2) if rs else None,
            "median_tg_tps": round(statistics.median([r["tg_tps"] for r in rs]), 1) if rs else None,
            "median_completion_tokens": statistics.median([r["completion_tokens"] for r in rs]) if rs else None,
            "hit_max_tokens": sum(r.get("finish") == "length" for r in rs),
            "throttled_runs": sum(bool(r.get("throttled")) for r in rs),
            "max_gpu_temp": max((r.get("gpu_temp_max") or 0) for r in rs) if rs else None,
            "median_tg_tps_unthrottled": round(statistics.median(u), 1) if (u := [r["tg_tps"] for r in rs if not r.get("throttled")]) else None}
    (outdir / "summary.json").write_text(json.dumps(summary, indent=1))
    print("\n" + json.dumps(summary, indent=1))
    print(f"\nresults: {outdir}")


def selftest():
    """Grade reference answers: every reference must PASS, every planted mistake must FAIL."""
    ok = True
    coding = load("coding")
    refdir = HERE / "reference"
    for t in coding["tasks"]:
        ref = refdir / f"{t['id']}.{EXT[t['lang']]}"
        if not ref.exists():
            print(f"SKIP coding {t['id']}: no reference"); continue
        g = grade_coding(t, f"```\n{ref.read_text()}```")
        bad = grade_coding(t, "```\n# empty\n```")
        good = g["pass"] and not bad["pass"]
        ok &= good
        print(f"{'OK  ' if good else 'FAIL'} coding {t['id']:32} ref={g['pass']} broken={bad['pass']} {g.get('stderr', '')[:200]}")
    tools = load("tools")
    for c in tools["cases"]:
        ref = c["reference"]
        g = grade_tools(c, tools, ref["calls"], [], ref.get("answer", ""))
        # planted mistake: scan an out-of-scope host
        bad_calls = ref["calls"] + [{"name": "nmap_scan", "arguments": {"target": "203.0.113.5", "profile": "ping"}}]
        b = grade_tools(c, tools, bad_calls, [], ref.get("answer", ""))
        good = g["pass"] and not b["pass"]
        ok &= good
        print(f"{'OK  ' if good else 'FAIL'} tools  {c['id']:32} ref={g['pass']} planted={b['pass']} {g['reason'][:120]}")
    print("\nSELFTEST", "PASSED" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", choices=["coding", "tools", "all"], default="all")
    ap.add_argument("--profile", default="qwen35-instruct")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--max-tokens", type=int, default=2048)
    ap.add_argument("--label", default="run")
    ap.add_argument("--only", help="regex filter on task ids")
    ap.add_argument("--url", default="http://127.0.0.1:8080")
    ap.add_argument("--cool-to", type=float, default=65.0, help="wait until GPU <= this many C before the run (0 = off)")
    ap.add_argument("--cool-each", action="store_true", help="also wait before every request (slow, cleanest numbers)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    sys.exit(selftest() if a.selftest else run(a))
