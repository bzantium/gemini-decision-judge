"""Progress of one run tag: done/total per experiment, cap use, last error, processes, limits.

    python bench/status.py free-2026-12-03
"""
from __future__ import annotations

import datetime as dt
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judges as J  # noqa: E402
import run  # noqa: E402


def alive(pid_file: Path) -> str:
    try:
        pid = int(pid_file.read_text().strip())
    except (FileNotFoundError, ValueError):
        return "no pid file"
    try:
        os.kill(pid, 0)
        return f"PID {pid} alive"
    except ProcessLookupError:
        return f"PID {pid} dead"
    except PermissionError:
        return f"PID {pid} alive (other user)"


def main(tag: str):
    d = run.RAW / tag
    now = dt.datetime.now(dt.UTC)
    print(f"run tag {tag}, {now.isoformat(timespec='seconds')}")
    print(f"{'exp':6} {'model':22} {'done':>11} {'reqs':>6} {'fail':>5} {'last hour':>9}  last error")
    for exp, model in run.EXPS.items():
        recs = run.read_jsonl(d / f"{exp}.jsonl")
        total = len(run.tasks_for(exp))
        done = len({r["rid"] for r in recs if r.get("ok")})
        fails = [r for r in recs if not r.get("ok")]
        hour = sum(1 for r in recs if r.get("ok") and r.get("t_start")
                   and (now - dt.datetime.fromisoformat(r["t_start"])).total_seconds() < 3600)
        last = fails[-1] if fails else None
        err = (f"{last['t_start'][:19]} HTTP {last.get('status')} {str(last.get('error'))[:70]}" if last else "-")
        perr = sum(1 for r in recs if r.get("ok") and r.get("parse_error"))
        if perr:
            err += f" | {perr} unparsed"
        print(f"{exp:6} {model:22} {done:>5}/{total:<5} {len(recs):>6} {len(fails):>5} {hour:>9}  {err}")
    print()
    for model, cap in run.CAP.items():
        c = run.Cap(model)
        print(f"cap {model:22} requests {c.requests:>5}/{cap['requests']} "
              f"tokens {c.tokens:>12,.0f}/{cap['tokens']:,}  (all tags + probes)")
    lim = run.read_jsonl(d / "fl_limits.jsonl")
    print("\nFlash-Lite limits seen:", "; ".join(
        f"{x['time'][:19]} {x.get('per')} {x.get('quota_id') or x.get('metric')} = {x.get('value')}" for x in lim) or "none yet")
    stop = d / "STOP"
    print("STOP:", stop.read_text().strip() if stop.exists() else "none")
    logs = d / "logs"
    for name in ("run_all", "d1", "fl"):
        print(f"process {name:8} {alive(logs / f'{name}.pid')}")
    ps = subprocess.run(["pgrep", "-af", f"bench/run.py --tag {tag}"], capture_output=True, text=True).stdout.strip()
    print("running:", ps.replace("\n", "; ") or "none")
    for name in ("d1", "fl"):
        p = logs / f"{name}.log"
        if p.exists():
            tail = p.read_text().strip().splitlines()[-1:] or [""]
            print(f"last {name} log: {tail[0][:160]}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.environ["RUN_TAG"])
