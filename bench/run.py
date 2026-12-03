"""Run one experiment for one judge: resumable, paced, capped. One JSON line per request.

    python bench/run.py --tag free-2026-12-03 --exp E1            # D1 on the 1,000 HS3 pairs
    python bench/run.py --tag smoke-2026-12-03 --exp E2 --smoke   # 5 pairs, a few requests

Experiments (docs/plan.md): E1 (D1) and E2 (FL) on the 1,000 HS3 pairs x 2 orders; E5 (D1)
companions on 100 pairs; E8 (FL) repeat of E2 on the 100 pairs; E3 (FL) 3 more samples on the
100 pairs, first order; E4_d1 and E4_fl on 400 MT-Bench items x 2 orders.

Every request (successes, 429s, 5xx, timeouts) is appended to ``results/raw/<tag>/<exp>.jsonl``
and counted against the working cap (docs/brief.md, Gate A), which is read from every run folder
before any request is sent. A request id that already has an ``ok`` record is skipped on restart.
SDK retries are off; this file does its own backoff. A ``STOP`` file in the run folder (written
on any sign of billing or a free-tier refusal, or by hand) stops every runner.
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import data as D  # noqa: E402
import judges as J  # noqa: E402
import ratelimit as R  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "results" / "raw"

# Working cap (docs/brief.md, Gate A): requests and tokens per model, every request counted.
CAP = {J.D1_MODEL: {"requests": 5000, "tokens": 12_500_000},
       J.FL_MODEL: {"requests": 5000, "tokens": 7_000_000}}
# Requests and tokens already spent by the probes (results/probe/, 2026-12-02): D1 9 requests,
# about 61k input tokens; Flash-Lite-family generateContent 7 requests (counted against FL).
PROBES = {J.D1_MODEL: {"requests": 9, "tokens": 61_000}, J.FL_MODEL: {"requests": 7, "tokens": 3_000}}

D1_LIMITS = {"rpm": 180, "tpm": 40_000}  # client side, below 200 RPM / 50k TPM (rate-limits page)
FL_START_RPM = int(os.environ.get("FL_START_RPM", "10"))  # free-tier limits are undocumented; adapted from the first 429; raise on the paid tier
MAX_TRANSIENT = 8  # attempts per request on 5xx / timeouts / per-minute 429s
MAX_HARD_FAILS = 5  # consecutive non-retryable errors before the runner gives up
E5_GAP_S = int(os.environ.get("E5_GAP_S", 0))  # E5(g), the late repeat, was dropped (2026-12-03); set to re-enable the gate

EXPS = {"E1": J.D1_MODEL, "E2": J.FL_MODEL, "E5": J.D1_MODEL, "E8": J.FL_MODEL, "E3": J.FL_MODEL,
        "E4_d1": J.D1_MODEL, "E4_fl": J.FL_MODEL}


def log(msg: str):
    print(f"{dt.datetime.now(dt.UTC).strftime('%Y-%m-%dT%H:%M:%SZ')} {msg}", flush=True)


# ------------------------------------------------------------------------------------- tasks
def _both(pairs, prefix, extra=None):
    """Both orders per pair, the first order alternating by pair so time and order don't align."""
    out = []
    for i, p in enumerate(pairs):
        for o in (("12", "21") if i % 2 == 0 else ("21", "12")):
            out.append({"rid": f"{prefix}:{p['pair_id']}:{o}", "pair": p, "order": o, "condition": "main",
                        **(extra or {})})
    return out


def _override(exp: str) -> dict:
    """Per-run-tag plan changes taken mid-run (results/raw/<tag>/plan_override.json), e.g. after a
    quota turns out lower than planned: {"E3": {"skip": true}, "E4_fl": {"n_items": 200}}."""
    tag = os.environ.get("RUN_TAG")
    f = Path(__file__).resolve().parent.parent / "results" / "raw" / str(tag) / "plan_override.json"
    if not tag or not f.is_file():
        return {}
    return json.loads(f.read_text()).get(exp, {})


def tasks_for(exp: str) -> list[dict]:
    o = _override(exp)
    if o.get("skip"):
        return []
    tasks = _tasks_for(exp)
    if "n_items" in o:  # keep the first n items (both orders), so they stay paired with the other judge
        keep = list(dict.fromkeys(t["pair"]["pair_id"] for t in tasks))[: o["n_items"]]
        tasks = [t for t in tasks if t["pair"]["pair_id"] in set(keep)]
    return tasks


def _tasks_for(exp: str) -> list[dict]:
    if exp in ("E1", "E2"):
        return _both(D.hs3_sample(), exp)
    if exp == "E8":
        return [dict(t, sample=2) for t in _both(D.hs3_subset(), exp)]
    if exp == "E3":
        return [{"rid": f"E3:{p['pair_id']}:12:s{k}", "pair": p, "order": "12", "condition": "main", "sample": k}
                for p in D.hs3_subset() for k in (3, 4, 5)]
    if exp in ("E4_d1", "E4_fl"):
        return _both(D.mtb_sample(), "E4")
    if exp == "E5":
        out = []
        for i, p in enumerate(D.hs3_subset()):
            conds = ["a", "a2", "c", "d"] + (["f"] if i < D.N_BIG else [])
            out += [{"rid": f"E5:{p['pair_id']}:12:{c}", "pair": p, "order": "12", "condition": c} for c in conds]
        return out
    raise ValueError(exp)


def smoke_tasks(exp: str, tasks: list[dict]) -> list[dict]:
    """A few requests per experiment on its first 5 pairs (36 requests over all seven)."""
    if exp == "E5":
        pairs = list(dict.fromkeys(t["pair"]["pair_id"] for t in tasks))[:5]
        want = [(pairs[0], "a"), (pairs[0], "a2"), (pairs[1], "c"), (pairs[2], "d"), (pairs[3], "f"), (pairs[4], "a")]
        by = {(t["pair"]["pair_id"], t["condition"]): t for t in tasks}
        return [by[w] for w in want]
    out, seen = [], set()
    for t in tasks:
        pid = t["pair"]["pair_id"]
        if pid not in seen and len(seen) < 5:
            seen.add(pid)
            out.append(t)
    return out


# ------------------------------------------------------------------------------ records, cap
def read_jsonl(path) -> list[dict]:
    out = []
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        out.append(json.loads(line))
                    except json.JSONDecodeError:  # a torn last line after a crash
                        pass
    except FileNotFoundError:
        pass
    return out


def record_files(raw: Path = RAW) -> list[str]:
    return [p for p in glob.glob(str(raw / "*" / "*.jsonl"))
            if not p.endswith((".meta.jsonl", "fl_limits.jsonl"))]


def billed_tokens(rec: dict) -> float:
    """Tokens a record counts against the cap: billed usage when returned; the estimate for a
    request that may have been processed (5xx, timeout); 0 for a 429."""
    if rec.get("billed_tokens") is not None:
        return rec["billed_tokens"]
    if rec.get("status") == 429:
        return 0
    return rec.get("est_tokens") or 0


class Cap:
    """Requests and tokens per model over every run folder, plus the probes. Refuses a request
    that would cross the working cap."""

    def __init__(self, model: str, raw: Path = RAW, cap: dict | None = None, probes: dict | None = None):
        self.model = model
        self.cap = (cap or CAP)[model]
        p = (probes if probes is not None else PROBES).get(model, {"requests": 0, "tokens": 0})
        self.requests, self.tokens = p["requests"], p["tokens"]
        for f in record_files(raw):
            for r in read_jsonl(f):
                if r.get("model") == model:
                    self.requests += 1
                    self.tokens += billed_tokens(r)

    def allows(self, est_tokens: float) -> bool:
        return self.requests + 1 <= self.cap["requests"] and self.tokens + est_tokens <= self.cap["tokens"]

    def add(self, rec: dict):
        self.requests += 1
        self.tokens += billed_tokens(rec)


def done_ids(path) -> set[str]:
    return {r["rid"] for r in read_jsonl(path) if r.get("ok")}


# ----------------------------------------------------------------------------------- runner
class Stop(Exception):
    pass


class Runner:
    def __init__(self, tag: str, exp: str, smoke: bool = False, client=None, raw: Path = RAW,
                 clock=time.monotonic, sleep=time.sleep, now=lambda: dt.datetime.now(dt.UTC), cap=None,
                 key: str | None = None):
        self.tag, self.exp, self.smoke = tag, exp, smoke
        self.model = EXPS[exp]
        self.is_d1 = self.model == J.D1_MODEL
        self.dir = raw / tag
        self.dir.mkdir(parents=True, exist_ok=True)
        self.path = self.dir / f"{exp}.jsonl"
        self.stop_file = self.dir / "STOP"
        self.limits_file = self.dir / "fl_limits.jsonl"
        self.clock, self.sleep, self.now = clock, sleep, now
        self.client = client
        self.key = key
        self.cap = cap or Cap(self.model, raw)
        self.est = R.TokenEstimator()
        if self.is_d1:
            self.rpm = R.Bucket(D1_LIMITS["rpm"], capacity=5, clock=clock, sleep=sleep)
            self.tpm = R.Bucket(D1_LIMITS["tpm"], clock=clock, sleep=sleep)
            self.rpd = None
        else:
            self.rpm = R.Bucket(FL_START_RPM, capacity=1, clock=clock, sleep=sleep)
            self.tpm = None
            self.rpd = None
            self._load_fl_limits()
        self.hard_fails = 0
        self.git_sha = None

    # ---- Flash-Lite limits learned from 429s, shared by every FL runner of this tag
    def _load_fl_limits(self):
        for row in read_jsonl(self.limits_file):
            self._apply_limit(row, persist=False)

    def _apply_limit(self, v: dict, persist: bool = True):
        val = v.get("value")
        if not isinstance(val, int) or val <= 0:
            return
        token = R.is_token_quota(v)
        if v.get("per") == "minute" and not token:
            rate = max(1.0, min(self.rpm.rate * 60, 0.8 * val))
            self.rpm.set_rate(rate, capacity=1)
        elif v.get("per") == "minute" and token:
            self.tpm = self.tpm or R.Bucket(0.8 * val, clock=self.clock, sleep=self.sleep)
            self.tpm.set_rate(0.8 * val)
        elif v.get("per") == "day" and not token:
            self.rpd = val
        if persist:
            row = {"time": self.now().isoformat(), "exp": self.exp, **v}
            with open(self.limits_file, "a") as f:
                f.write(json.dumps(row) + "\n")
            log(f"FL limit observed: {v.get('per')} {v.get('quota_id') or v.get('metric')} = {val}")

    def _today_requests(self) -> int:
        """Requests to this model since the last midnight Pacific (all tags), counted from the
        records once per Pacific day, then in memory (one runner per model at a time)."""
        local = self.now().astimezone(R.PACIFIC)
        start = local.replace(hour=0, minute=0, second=0, microsecond=0)
        if getattr(self, "_day", None) == start:
            return self._day_count
        n = 0
        for f in record_files(self.dir.parent):
            for r in read_jsonl(f):
                if r.get("model") == self.model and r.get("t_start"):
                    if dt.datetime.fromisoformat(r["t_start"]) >= start:
                        n += 1
        self._day, self._day_count = start, n
        return n

    # ---- helpers
    def check_stop(self):
        if self.stop_file.exists():
            raise Stop(f"STOP file present: {self.stop_file.read_text().strip()[:300]}")

    def write_stop(self, reason: str):
        with open(self.stop_file, "a") as f:
            f.write(f"{self.now().isoformat()} {self.exp}: {reason}\n")
        raise Stop(reason)

    def write(self, rec: dict):
        if getattr(self, "_day", None) is not None:
            self._day_count += 1
        line = json.dumps(rec, ensure_ascii=False, default=str)
        if self.key and self.key in line:
            raise Stop("refusing to write a record that contains the API key")
        with open(self.path, "a") as f:
            f.write(line + "\n")

    def raw_tokens(self, text: str, questions: dict | None, domain: str) -> float:
        cpt = R.chars_per_token(domain)
        if questions is None:  # FL: prompt plus input, about 30 output tokens
            return (len(J.FL_PROMPT) + len(text)) / cpt + 30
        q = sum(40 + (len(v.get("instructions", "")) + len(json.dumps(v.get("criteria", "")))) / 4
                for v in questions.values())
        return len(text) / cpt + q

    def sleep_until(self, seconds: float, why: str):
        log(f"sleeping {seconds / 60:.1f} min: {why}")
        end = self.clock() + seconds
        while (left := end - self.clock()) > 0:
            self.check_stop()
            self.sleep(min(left, 60))

    def e5_gate(self):
        """E5 is sent at least 12 h after E1's first-order calls on the same 100 pairs (E5(g))."""
        e1 = {r["rid"]: r for r in read_jsonl(self.dir / "E1.jsonl") if r.get("ok")}
        ts = []
        for p in D.hs3_subset():
            r = e1.get(f"E1:{p['pair_id']}:12")
            if r is None:
                self.write_stop(f"E5 needs E1's first-order call on {p['pair_id']}; run E1 first")
            ts.append(dt.datetime.fromisoformat(r["t_start"]))
        ready = max(ts) + dt.timedelta(seconds=E5_GAP_S)
        wait = (ready - self.now()).total_seconds()
        if wait > 0:
            self.sleep_until(wait, f"E5 gate: 12 h after the last E1 first-order call on the E5 pairs ({ready.isoformat()})")

    # ---- one request, with backoff
    def send(self, task: dict) -> dict | None:
        pair, order, cond = task["pair"], task["order"], task["condition"]
        text = D.render(pair, order)
        questions = J.d1_questions(cond) if self.is_d1 else None
        key = f"{pair['domain']}:{cond}"
        raw = self.raw_tokens(text, questions, pair["domain"])
        transient = 0
        while True:
            self.check_stop()
            est = self.est.estimate(raw, key)
            if not self.cap.allows(est):
                raise Stop(f"working cap reached for {self.model}: {self.cap.requests} requests, "
                           f"{self.cap.tokens:,.0f} tokens (cap {self.cap.cap})")
            if self.rpd is not None and self._today_requests() >= self.rpd:
                self.sleep_until(R.seconds_to_pacific_midnight(self.now()), f"daily limit {self.rpd} reached")
                continue
            self.rpm.take(1)
            if self.tpm is not None:
                self.tpm.take(est)
            t_start = self.now().isoformat()
            res = J.call_d1(self.client, text, questions) if self.is_d1 else J.call_fl(self.client, text)
            rec = {"rid": task["rid"], "exp": self.exp, "run_tag": self.tag, "model": self.model,
                   "pair_id": pair["pair_id"], "domain": pair["domain"], "label": pair["label"],
                   "order": order, "condition": cond, "sample": task.get("sample", 1),
                   "n_questions": len(questions) if questions else None, "input_chars": len(text),
                   "t_start": t_start, "attempt": transient + 1, "ok": res["ok"], "status": res["status"],
                   "latency_ms": round(res["latency_ms"], 1), "server_timing_ms": J.server_timing(res.get("headers")),
                   "headers": res.get("headers"), "est_tokens": round(est), "git_sha": self.git_sha}
            if res["ok"]:
                body = res["body"]
                if self.is_d1:
                    usage = body.get("usage") or {}
                    billed = usage.get("total_input_tokens")
                    rec.update(usage=usage, answers=body.get("answers"))
                    try:
                        rec["parsed"] = J.parse_d1(body)
                    except Exception as e:  # noqa: BLE001
                        rec["parse_error"] = repr(e)[:500]
                else:
                    usage = body.get("usage_metadata") or {}
                    billed = usage.get("total_token_count")
                    cand = (body.get("candidates") or [{}])[0]
                    rec.update(usage=usage, text=res.get("text"), finish_reason=cand.get("finish_reason"),
                               model_version=body.get("model_version"), response_id=body.get("response_id"),
                               config=J.FL_CONFIG)
                    try:
                        rec["parsed"] = J.parse_fl(res.get("text"))
                    except Exception as e:  # noqa: BLE001
                        rec["parse_error"] = repr(e)[:500]
                rec["billed_tokens"] = billed
                if billed is not None:
                    in_tok = billed if self.is_d1 else usage.get("prompt_token_count", billed)
                    self.est.update(raw if self.is_d1 else raw - 30, key, in_tok)
                    if self.tpm is not None:
                        self.tpm.adjust(billed - est)
                self.write(rec)
                self.cap.add(rec)
                self.hard_fails = 0
                return rec

            # failure: keep it, count it, decide
            status = res["status"]
            quota = R.parse_quota(res.get("error_body")) if status == 429 else None
            rec.update(error_type=res.get("error_type"), error=res.get("error"),
                       error_body=res.get("error_body"), quota=quota)
            self.write(rec)
            self.cap.add(rec)
            reason = R.stop_reason(status, f"{res.get('error')} {json.dumps(res.get('error_body'), default=str)}", quota)
            if reason:
                self.write_stop(reason)
            if status == 429:
                self.rpm.drain()
                if self.tpm is not None:
                    self.tpm.drain()
                per_day = False
                for v in (quota or {}).get("violations", []):
                    if not self.is_d1:
                        self._apply_limit(v)
                    if v.get("per") == "day":
                        per_day = True
                        if not self.is_d1 and not R.is_token_quota(v) and isinstance(v.get("value"), int):
                            if v["value"] * 7 < len(tasks_for("E2")):
                                self.write_stop(f"Flash-Lite daily limit {v['value']} is too low for E2 "
                                                f"({len(tasks_for('E2'))} requests) within 7 days")
                if per_day:
                    self.sleep_until(R.seconds_to_pacific_midnight(self.now()), "per-day quota (429)")
                    continue
                transient += 1
                wait = max(quota.get("retry_s") or 0, R.backoff_s(transient, base=15))
            elif status is None or (isinstance(status, int) and (status >= 500 or status == 408)):
                transient += 1
                wait = R.backoff_s(transient)
            else:  # 400, 404 and the like: not retryable
                self.hard_fails += 1
                log(f"{task['rid']}: HTTP {status} {str(res.get('error'))[:300]}")
                if self.hard_fails >= MAX_HARD_FAILS:
                    self.write_stop(f"{self.hard_fails} consecutive non-retryable errors, last HTTP {status}")
                return None
            if transient >= MAX_TRANSIENT:
                log(f"{task['rid']}: giving up after {transient} attempts (last HTTP {status})")
                return None
            log(f"{task['rid']}: HTTP {status}, retry {transient} in {wait:.0f} s")
            self.sleep_until(wait, f"backoff after HTTP {status}") if wait > 60 else self.sleep(wait)

    def run(self, limit: int | None = None) -> dict:
        tasks = tasks_for(self.exp)
        if self.smoke:
            tasks = smoke_tasks(self.exp, tasks)
        if limit:
            tasks = tasks[:limit]
        done = done_ids(self.path)
        todo = [t for t in tasks if t["rid"] not in done]
        log(f"{self.exp} ({self.model}): {len(tasks)} tasks, {len(done & {t['rid'] for t in tasks})} done, "
            f"{len(todo)} to go; cap so far {self.cap.requests} requests, {self.cap.tokens:,.0f} tokens")
        if todo and self.exp == "E5" and not self.smoke:
            self.e5_gate()
        ok = fail = 0
        for i, t in enumerate(todo):
            rec = self.send(t)
            if rec is None:
                fail += 1
            else:
                ok += 1
            if (i + 1) % 25 == 0 or i + 1 == len(todo):
                log(f"{self.exp}: {i + 1}/{len(todo)} sent this run ({ok} ok, {fail} gave up); "
                    f"cap {self.cap.requests} req, {self.cap.tokens:,.0f} tok")
        return {"ok": ok, "failed": fail, "todo": len(todo)}


def write_meta(runner: Runner, args):
    import harness

    m = harness.meta({"exp": runner.exp, "model": runner.model, "smoke": runner.smoke,
                      "d1_limits": D1_LIMITS, "fl_start_rpm": FL_START_RPM, "cap": CAP[runner.model],
                      "seed": D.SEED, "d1_question": J.Q_CHOICE, "fl_prompt": J.FL_PROMPT, "fl_config": J.FL_CONFIG})
    runner.git_sha = m["git_sha"]
    with open(runner.dir / f"{runner.exp}.meta.jsonl", "a") as f:
        f.write(json.dumps(m) + "\n")


def make_client():
    from google import genai

    return genai.Client(api_key=os.environ["GEMINI_API_KEY"],
                        http_options={"api_version": "v1beta", "retry_options": {"attempts": 1},
                                      "timeout": 180_000})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--exp", required=True, choices=sorted(EXPS))
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    os.environ.setdefault("BENCH_PACKAGES", "google-genai,numpy,pyarrow")
    runner = Runner(args.tag, args.exp, smoke=args.smoke, client=make_client(),
                    key=os.environ.get("GEMINI_API_KEY"))
    write_meta(runner, args)
    try:
        out = runner.run(limit=args.limit)
        log(f"{args.exp} finished: {out}")
    except Stop as e:
        log(f"STOP {args.exp}: {e}")
        sys.exit(2)


if __name__ == "__main__":
    main()
