"""CPU tests for the run code: parsers, pacing, quota parsing, cap, resume. No network."""
import datetime as dt
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bench"))
import data as D  # noqa: E402
import judges as J  # noqa: E402
import ratelimit as R  # noqa: E402
import run  # noqa: E402

HAVE_DATA = D.HS3_FILE.exists() and D.MTB_FILE.exists()


class FakeClock:
    def __init__(self):
        self.t = 0.0
        self.slept = []

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.slept.append(s)
        self.t += s


# ------------------------------------------------------------------------------------ parsers
def test_parse_d1():
    body = {"answers": {"pref_choice": {"choice": "A", "confidence": 0.86, "type": "choice",
                                        "probabilities": {"A": 0.8590990473333733, "B": 0.14090095266662678}}}}
    p = J.parse_d1(body)
    assert p["p_a"] == 0.8590990473333733 and p["verdict"] == "A" and p["choice"] == "A"
    with pytest.raises(KeyError):
        J.parse_d1({"answers": {}})


@pytest.mark.parametrize("text,better,p_a,conflict", [
    ('{"better": "A", "p_a": 85}', "A", 0.85, False),
    ('```json\n{"better": "B", "p_a": 20}\n```', "B", 0.20, False),
    ('{"better": "A", "p_a": 30}', "A", 0.30, True),
    ('{"p_a": "70%", "better": "b"}', "B", 0.70, True),
    ('{"better": "B", "p_a": 50}', "B", 0.50, False),
])
def test_parse_fl(text, better, p_a, conflict):
    p = J.parse_fl(text)
    assert p["better"] == better and abs(p["p_a"] - p_a) < 1e-12 and p["conflict"] == conflict
    assert p["verdict"] == ("A" if p_a > 0.5 else "B" if p_a < 0.5 else better)


@pytest.mark.parametrize("text", [None, "", "A", '{"better": "C", "p_a": 50}', '{"better": "A", "p_a": 150}',
                                  '{"better": "A"}'])
def test_parse_fl_rejects(text):
    with pytest.raises((ValueError, TypeError)):
        J.parse_fl(text)


def test_server_timing():
    assert J.server_timing({"server-timing": "gfet4t7; dur=436"}) == 436.0
    assert J.server_timing({}) is None and J.server_timing(None) is None


def test_questions():
    assert list(J.d1_questions("a")) == ["pref_choice"]
    assert len(J.d1_questions("c")) == 100 and len(J.d1_questions("d")) == 100
    assert len(J.d1_questions("f")) == 1000
    d = J.d1_questions("d")
    assert d["pref_choice"] == J.Q_CHOICE and "r_ov_n0" in d  # the reversed "Is B better?"
    assert len({json.dumps(v, sort_keys=True) for v in d.values()}) == 100  # all distinct


# ------------------------------------------------------------------------------ rate limiting
def test_bucket_paces_rate():
    c = FakeClock()
    b = R.Bucket(60, capacity=1, clock=c, sleep=c.sleep)  # 1 per second, starts empty
    for _ in range(10):
        b.take(1)
    assert abs(c.t - 10.0) < 1e-9


def test_bucket_tokens_and_oversized_request():
    c = FakeClock()
    b = R.Bucket(40_000, clock=c, sleep=c.sleep)  # 40k per minute, capacity 40k, starts empty
    b.take(20_000)
    assert abs(c.t - 30) < 1e-6
    # A 52k request waits for a full bucket (a full idle window), then goes negative.
    b.take(52_000)
    assert abs(c.t - 90) < 1e-6
    assert b.level < 0
    b.take(1_000)  # the deficit delays the next one: 13k / (40k/60 s) = 19.5 s
    assert abs(c.t - 109.5) < 1e-6


def test_bucket_adjust_and_drain():
    c = FakeClock()
    b = R.Bucket(60_000, clock=c, sleep=c.sleep, start=60_000)
    b.take(10_000)
    b.adjust(5_000)  # billed 5k more than estimated
    assert abs(b.level - 45_000) < 1e-6
    b.drain()
    assert b.level == 0


def test_estimator_corrects_from_usage():
    e = R.TokenEstimator(alpha=1.0)
    assert e.estimate(1000, "code:main") == pytest.approx(1100)
    e.update(1000, "code:main", 1300)
    assert e.estimate(1000, "code:main") == pytest.approx(1300)
    assert e.estimate(1000, "stem:main") == pytest.approx(1100)


QUOTA_429 = {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED",
                       "message": "You exceeded your current quota, please check your plan and billing details.",
                       "details": [
                           {"@type": "type.googleapis.com/google.rpc.QuotaFailure", "violations": [
                               {"quotaMetric": "generativelanguage.googleapis.com/generate_content_free_tier_requests",
                                "quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier",
                                "quotaDimensions": {"location": "global", "model": "gemini-3.5-flash-lite"},
                                "quotaValue": "1000"}]},
                           {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "41s"}]}}


def test_parse_quota_and_stop_reason():
    q = R.parse_quota(QUOTA_429)
    assert q["retry_s"] == 41.0
    v = q["violations"][0]
    assert v["per"] == "day" and v["value"] == 1000 and not R.is_token_quota(v)
    # an ordinary free-tier 429 mentions "billing" but is not a billing sign
    assert R.stop_reason(429, QUOTA_429["error"]["message"], q) is None
    paid = json.loads(json.dumps(QUOTA_429).replace("_free_tier", "").replace("-FreeTier", ""))
    assert "non-free-tier" in R.stop_reason(429, "", R.parse_quota(paid))
    zero = json.loads(json.dumps(QUOTA_429).replace('"1000"', '"0"'))
    assert "limit of 0" in R.stop_reason(429, "", R.parse_quota(zero))
    assert R.stop_reason(403, "PERMISSION_DENIED", None)
    assert R.stop_reason(400, "bad request", None) is None
    assert R.stop_reason(503, "unavailable", None) is None
    msg_only = R.parse_quota({"error": {"message": "Quota exceeded ... PerMinute ... limit: 15, model: x"}})
    assert msg_only["violations"][0]["value"] == 15 and msg_only["violations"][0]["per"] == "minute"


def test_pacific_midnight():
    now = dt.datetime(2026, 12, 3, 7, 0, tzinfo=dt.UTC)  # 23:00 PST on Dec 2
    assert R.seconds_to_pacific_midnight(now, margin_s=0) == 3600


# ------------------------------------------------------------------------------- resume, cap
def test_resume_and_cap(tmp_path):
    d = tmp_path / "raw" / "t1"
    d.mkdir(parents=True)
    recs = [{"rid": "E1:x:12", "model": J.D1_MODEL, "ok": True, "billed_tokens": 1000},
            {"rid": "E1:x:21", "model": J.D1_MODEL, "ok": False, "status": 429, "est_tokens": 900},
            {"rid": "E1:x:21", "model": J.D1_MODEL, "ok": False, "status": 503, "est_tokens": 900}]
    (d / "E1.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs) + '{"rid": "torn')
    (d / "E1.meta.jsonl").write_text('{"model": "gemini-decision-1"}\n')
    assert run.done_ids(d / "E1.jsonl") == {"E1:x:12"}
    cap = run.Cap(J.D1_MODEL, raw=tmp_path / "raw", cap={J.D1_MODEL: {"requests": 5, "tokens": 3000}}, probes={})
    assert cap.requests == 3 and cap.tokens == 1900  # 429 counts as a request, 0 tokens
    assert cap.allows(1000) and not cap.allows(1200)
    cap.add({"billed_tokens": 10})
    cap.add({"billed_tokens": 10})
    assert not cap.allows(0)  # 5 requests used


# ------------------------------------------------------------------------- runner, no network
@pytest.mark.skipif(not HAVE_DATA, reason="needs .cache/data")
def test_samples_fixed():
    s = D.hs3_sample()
    sub = D.hs3_subset()
    assert len(s) == 1000 and len({p["pair_id"] for p in s}) == 1000
    assert [p["pair_id"] for p in s[:100]] == [p["pair_id"] for p in s if p["pair_id"] in {q["pair_id"] for q in sub}]
    assert {p["pair_id"] for p in sub} <= {p["pair_id"] for p in s}
    assert len(D.mtb_items()) == 1253 and len(D.mtb_sample()) == 400
    t = D.render(s[0], "21")
    assert t.index(s[0]["r2"][:50]) < t.index("## Response B")
    n = {e: len(run.tasks_for(e)) for e in run.EXPS}
    assert n == {"E1": 2000, "E2": 2000, "E5": 430, "E8": 200, "E3": 300, "E4_d1": 800, "E4_fl": 800}
    assert sum(len(run.smoke_tasks(e, run.tasks_for(e))) for e in run.EXPS) <= 40


def _fake_d1(seq):
    """call_d1 replacement returning the given results in turn."""
    it = iter(seq)

    def call(client, text, questions):
        r = next(it)
        if r == "ok":
            return {"ok": True, "status": 200, "latency_ms": 400.0, "headers": {"server-timing": "gfet4t7; dur=390"},
                    "body": {"answers": {"pref_choice": {"choice": "A", "probabilities": {"A": 0.7, "B": 0.3}}},
                             "usage": {"total_input_tokens": 1500}}}
        return {"ok": False, "status": r, "latency_ms": 50.0, "headers": None, "error": f"HTTP {r}",
                "error_body": {"error": {"code": r, "message": "x"}}}
    return call


@pytest.mark.skipif(not HAVE_DATA, reason="needs .cache/data")
def test_runner_resume_backoff_and_stop(tmp_path, monkeypatch):
    c = FakeClock()
    now = [dt.datetime(2026, 12, 3, tzinfo=dt.UTC)]
    raw = tmp_path / "raw"
    mk = lambda: run.Runner("t", "E1", smoke=True, raw=raw, clock=c, sleep=c.sleep, now=lambda: now[0],  # noqa: E731
                            cap=run.Cap(J.D1_MODEL, raw=raw, probes={}), key="SECRETKEY")
    # 5 smoke tasks: one 503 then ok, ok, 429 then ok, then a crash (StopIteration) mid-run
    monkeypatch.setattr(J, "call_d1", _fake_d1([503, "ok", "ok", 429, "ok"]))
    with pytest.raises(StopIteration):
        mk().run()
    recs = run.read_jsonl(raw / "t" / "E1.jsonl")
    assert [r["status"] for r in recs] == [503, 200, 200, 429, 200]
    assert recs[1]["server_timing_ms"] == 390.0 and recs[1]["parsed"]["p_a"] == 0.7
    assert recs[1]["attempt"] == 2 and recs[0]["rid"] == recs[1]["rid"]
    # restart: the 3 done ids are skipped, only the remaining 2 are sent
    monkeypatch.setattr(J, "call_d1", _fake_d1(["ok", "ok"]))
    r = mk()
    out = r.run()
    assert out == {"ok": 2, "failed": 0, "todo": 2}
    assert len(run.done_ids(raw / "t" / "E1.jsonl")) == 5
    assert r.cap.requests == 7
    # a 403 writes STOP, and every later runner refuses to start sending
    (raw / "t" / "E1.jsonl").unlink()
    monkeypatch.setattr(J, "call_d1", _fake_d1([403]))
    with pytest.raises(run.Stop):
        mk().run()
    assert (raw / "t" / "STOP").exists()
    with pytest.raises(run.Stop):
        mk().run()


@pytest.mark.skipif(not HAVE_DATA, reason="needs .cache/data")
def test_runner_refuses_past_cap(tmp_path, monkeypatch):
    c = FakeClock()
    raw = tmp_path / "raw"
    cap = run.Cap(J.D1_MODEL, raw=raw, cap={J.D1_MODEL: {"requests": 2, "tokens": 10**9}}, probes={})
    monkeypatch.setattr(J, "call_d1", _fake_d1(["ok"] * 5))
    r = run.Runner("t", "E1", smoke=True, raw=raw, clock=c, sleep=c.sleep, cap=cap)
    with pytest.raises(run.Stop, match="cap"):
        r.run()
    assert len(run.read_jsonl(raw / "t" / "E1.jsonl")) == 2


@pytest.mark.skipif(not HAVE_DATA, reason="needs .cache/data")
def test_fl_learns_limits_from_429(tmp_path, monkeypatch):
    c = FakeClock()
    now = [dt.datetime(2026, 12, 3, 7, 0, tzinfo=dt.UTC)]

    def sleep(s):
        c.sleep(s)
        now[0] += dt.timedelta(seconds=s)

    per_min = json.loads(json.dumps(QUOTA_429).replace("PerDay", "PerMinute").replace('"1000"', '"15"'))
    seq = iter([{"ok": False, "status": 429, "latency_ms": 1, "error": "429", "error_body": per_min},
                {"ok": False, "status": 429, "latency_ms": 1, "error": "429", "error_body": QUOTA_429}]
               + [{"ok": True, "status": 200, "latency_ms": 300, "headers": {}, "text": '{"better": "A", "p_a": 80}',
                   "body": {"usage_metadata": {"prompt_token_count": 1500, "total_token_count": 1510},
                            "candidates": [{"finish_reason": "STOP"}]}}] * 10)
    monkeypatch.setattr(J, "call_fl", lambda client, text: next(seq))
    raw = tmp_path / "raw"
    r = run.Runner("t", "E2", smoke=True, raw=raw, clock=c, sleep=sleep, now=lambda: now[0],
                   cap=run.Cap(J.FL_MODEL, raw=raw, probes={}))
    out = r.run()
    assert out["ok"] == 5
    lim = run.read_jsonl(raw / "t" / "fl_limits.jsonl")
    assert [(x["per"], x["value"]) for x in lim] == [("minute", 15), ("day", 1000)]
    assert r.rpd == 1000 and r.rpm.rate * 60 <= 10
    assert any(s >= 3600 for s in c.slept) or sum(c.slept) >= 3600  # waited for the Pacific midnight
    # a new FL runner of the same tag starts from the learned limits
    r2 = run.Runner("t", "E8", smoke=True, raw=raw, clock=c, sleep=sleep, now=lambda: now[0],
                    cap=run.Cap(J.FL_MODEL, raw=raw, probes={}))
    assert r2.rpd == 1000
