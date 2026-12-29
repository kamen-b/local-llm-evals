"""GPU/CPU thermal telemetry (no root needed).

Sources: nvidia-smi (GPU temp, SM clock, power, util, throttle reasons),
/sys/class/hwmon coretemp (CPU package), hp hwmon (fan rpm),
/sys/firmware/acpi/platform_profile, AC adapter state.
"""
from __future__ import annotations

import subprocess
import threading
import time
from pathlib import Path

# nvidia-smi clocks_event_reasons bitmask (nvml.h)
REASONS = {
    0x1: "gpu_idle", 0x2: "app_clocks", 0x4: "sw_power_cap", 0x8: "hw_slowdown",
    0x10: "sync_boost", 0x20: "sw_thermal", 0x40: "hw_thermal", 0x80: "hw_power_brake",
    0x100: "display_clock",
}
THERMAL_MASK = 0x8 | 0x20 | 0x40 | 0x80  # anything that means "slowed down by heat/power delivery"
QUERY = "temperature.gpu,clocks.sm,power.draw,enforced.power.limit,utilization.gpu,memory.used,pstate,clocks_event_reasons.active"


def _hwmon(name: str) -> Path | None:
    for h in Path("/sys/class/hwmon").glob("hwmon*"):
        try:
            if (h / "name").read_text().strip() == name:
                return h
        except OSError:
            pass
    return None


_CORETEMP, _HP = _hwmon("coretemp"), _hwmon("hp")


def decode(mask: int) -> list[str]:
    return [n for b, n in REASONS.items() if mask & b]


def _num(s: str):
    s = s.strip().split()[0] if s.strip() else ""
    try:
        return float(s)
    except ValueError:
        return None


def sample() -> dict:
    """One telemetry snapshot."""
    d = {"t": time.time()}
    try:
        out = subprocess.run(["nvidia-smi", f"--query-gpu={QUERY}", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5).stdout.strip().split(",")
        temp, clk, pw, lim, util, mem, pstate, reasons = [x.strip() for x in out]
        mask = int(reasons, 16)
        d.update(gpu_temp=_num(temp), gpu_clock=_num(clk), gpu_power=_num(pw), gpu_power_limit=_num(lim),
                 gpu_util=_num(util), vram_mib=_num(mem), pstate=pstate, reasons_mask=mask,
                 throttled=bool(mask & THERMAL_MASK), reasons=",".join(decode(mask)))
    except Exception as e:  # keep running even if a sample fails
        d["gpu_error"] = str(e)
    try:
        d["cpu_pkg_temp"] = int((_CORETEMP / "temp1_input").read_text()) / 1000 if _CORETEMP else None
    except OSError:
        d["cpu_pkg_temp"] = None
    if _HP:
        for i in (1, 2):
            try:
                d[f"fan{i}_rpm"] = int((_HP / f"fan{i}_input").read_text())
            except OSError:
                pass
    return d


def environment() -> dict:
    """Static context worth recording with every benchmark."""
    def rd(p):
        try:
            return Path(p).read_text().strip()
        except OSError:
            return None
    ac = None
    for ps in Path("/sys/class/power_supply").glob("*"):
        if rd(ps / "type") == "Mains":
            ac = rd(ps / "online") == "1"
    return {"platform_profile": rd("/sys/firmware/acpi/platform_profile"), "ac_online": ac,
            "gpu_power_limit_w": sample().get("gpu_power_limit")}


def wait_cool(max_gpu_c: float = 65.0, timeout_s: float = 600, quiet: bool = False) -> float:
    """Block until GPU temperature <= max_gpu_c (or timeout). Returns the temperature reached."""
    t0 = time.time()
    while True:
        t = sample().get("gpu_temp") or 0
        if t <= max_gpu_c or time.time() - t0 > timeout_s:
            return t
        if not quiet:
            print(f"  cooling: GPU {t:.0f} C > {max_gpu_c:.0f} C, waiting...", flush=True)
        time.sleep(10)


class Sampler(threading.Thread):
    """Background sampler; keeps every snapshot so results can be windowed per request."""

    def __init__(self, interval: float = 1.0):
        super().__init__(daemon=True)
        self.interval, self.samples = interval, []
        self._stop = threading.Event()

    def run(self):
        while not self._stop.is_set():
            self.samples.append(sample())
            self._stop.wait(self.interval)

    def stop(self):
        self._stop.set()

    def window(self, t0: float, t1: float) -> dict:
        """Summarise samples taken between t0 and t1."""
        w = [s for s in self.samples if t0 <= s["t"] <= t1 and "gpu_temp" in s]
        if not w:
            return {}
        return {"gpu_temp_max": max(s["gpu_temp"] for s in w),
                "gpu_clock_min": min(s["gpu_clock"] for s in w),
                "cpu_pkg_temp_max": max((s.get("cpu_pkg_temp") or 0) for s in w),
                "throttled": any(s["throttled"] for s in w),
                "throttle_reasons": sorted({r for s in w for r in s["reasons"].split(",")
                                            if r and r not in ("gpu_idle",)})}

    @property
    def peak_vram(self) -> float:
        return max((s.get("vram_mib") or 0) for s in self.samples) if self.samples else 0


if __name__ == "__main__":
    import json
    print(json.dumps({"environment": environment(), "sample": sample()}, indent=1))
