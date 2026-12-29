"""Run untrusted, model-generated code inside a bubblewrap sandbox.

Isolation (no root needed; uses unprivileged user namespaces):
  * --unshare-all   new user/pid/net/ipc/uts/cgroup namespaces -> no network at all
  * read-only binds of /usr (+ merged-usr symlinks) and the node install; nothing else from $HOME
  * the only writable path is a fresh per-run work dir mounted at /work
  * --clearenv, --die-with-parent, --new-session (blocks TIOCSTI terminal injection)
  * prlimit: CPU seconds, max file size, max processes; plus a wall-clock timeout
This is a test harness sandbox, not a hardened jail: it is meant to stop accidents and
casual misbehaviour (rm -rf ~, network calls, fork bombs), not a determined kernel exploit.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path


def _node_bin() -> str | None:
    node = shutil.which("node")
    return str(Path(node).resolve()) if node else None


@dataclass
class RunResult:
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool


def run_sandboxed(files: dict[str, str], argv: list[str], stdin: str = "",
                  timeout: float = 20.0, cpu_seconds: int = 15) -> RunResult:
    """Write `files` into a fresh work dir, then run `argv` (cwd=/work) in the sandbox."""
    work = Path(tempfile.mkdtemp(prefix="llmlab-sbx-"))
    try:
        for name, content in files.items():
            p = (work / name).resolve()
            if work not in p.parents and p != work:
                raise ValueError(f"refusing path outside work dir: {name}")
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content)

        node = _node_bin()
        path_env = "/usr/bin:/bin"
        bw = ["bwrap",
              "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
              "--ro-bind", "/usr", "/usr",
              "--symlink", "usr/bin", "/bin", "--symlink", "usr/sbin", "/sbin",
              "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
              "--ro-bind-try", "/etc/alternatives", "/etc/alternatives",
              "--ro-bind-try", "/etc/ld.so.cache", "/etc/ld.so.cache",
              "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
              "--bind", str(work), "/work", "--chdir", "/work",
              "--setenv", "HOME", "/work", "--setenv", "LANG", "C.UTF-8",
              "--setenv", "TMPDIR", "/tmp"]
        if node and not node.startswith("/usr/"):  # e.g. nvm: bind only that install, read-only
            prefix = str(Path(node).parent.parent)
            bw += ["--ro-bind", prefix, prefix]
            path_env = f"{Path(node).parent}:{path_env}"
        bw += ["--setenv", "PATH", path_env]

        limits = ["prlimit", f"--cpu={cpu_seconds}", "--fsize=52428800", "--nproc=256", "--"]
        try:
            p = subprocess.run(bw + limits + argv, input=stdin, capture_output=True,
                               text=True, timeout=timeout)
            return RunResult(p.returncode, p.stdout[-20000:], p.stderr[-20000:], False)
        except subprocess.TimeoutExpired as e:
            out = (e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
            return RunResult(-1, out[-20000:], "TIMEOUT", True)
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    # Self-test: proves isolation properties. Each line should say OK.
    checks = {
        "python runs": (["python3", "-c", "print(6*7)"], lambda r: r.stdout.strip() == "42"),
        "node runs": (["node", "-e", "console.log(6*7)"], lambda r: r.stdout.strip() == "42"),
        "typescript (node type stripping)": (["node", "t.ts"], lambda r: r.stdout.strip() == "42"),
        "no network": (["python3", "-c",
                        "import socket;socket.create_connection(('1.1.1.1',53),2)"],
                       lambda r: r.exit_code != 0),
        "no localhost (llama-server)": (["python3", "-c",
                        "import socket;socket.create_connection(('127.0.0.1',8080),2)"],
                       lambda r: r.exit_code != 0),
        "host files not visible": (["test", "-e", str(Path(__file__).resolve())], lambda r: r.exit_code != 0),
        "/usr read-only": (["bash", "-c", "touch /usr/x"], lambda r: r.exit_code != 0),
        "/work writable": (["bash", "-c", "echo hi > f && cat f"], lambda r: r.stdout.strip() == "hi"),
        "timeout enforced": (["bash", "-c", "sleep 30"], lambda r: r.timed_out),
    }
    for name, (argv, ok) in checks.items():
        r = run_sandboxed({"t.ts": "const x: number = 42; console.log(x);"}, argv,
                          timeout=3 if "timeout" in name else 20)
        print(f"{'OK  ' if ok(r) else 'FAIL'} {name}" + ("" if ok(r) else f"  -> {r}"))
