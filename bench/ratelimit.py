"""Client-side pacing: token buckets per model, quota parsing from 429 bodies, backoff.

The clock and sleep are injectable so the tests run without waiting.
"""
from __future__ import annotations

import datetime as dt
import re
import time
from zoneinfo import ZoneInfo

PACIFIC = ZoneInfo("America/Los_Angeles")


class Bucket:
    """Token bucket that may go negative: ``take(n)`` waits until at least ``min(n, capacity)``
    is available, then debits ``n``. A request larger than the bucket is therefore sent once the
    bucket is full (a full idle window) and the deficit delays the next ones. Starts empty, so a
    fresh process never bursts on top of the previous one's window."""

    def __init__(self, rate_per_min: float, capacity: float | None = None, start: float = 0.0,
                 clock=time.monotonic, sleep=time.sleep):
        self.rate = rate_per_min / 60.0
        self.capacity = capacity if capacity is not None else rate_per_min
        self.level = start
        self.clock, self.sleep = clock, sleep
        self.t = clock()

    def _refill(self):
        now = self.clock()
        self.level = min(self.capacity, self.level + (now - self.t) * self.rate)
        self.t = now

    def wait_time(self, n: float) -> float:
        self._refill()
        need = min(n, self.capacity) - self.level
        return 0.0 if need <= 1e-6 * max(1.0, self.capacity) else need / self.rate

    def take(self, n: float = 1.0) -> float:
        waited = 0.0
        while (w := self.wait_time(n)) > 0:
            self.sleep(w)
            waited += w
        self._refill()
        self.level -= n
        return waited

    def adjust(self, delta: float):
        """Correct a debit after the fact (estimated tokens -> billed tokens)."""
        self._refill()
        self.level -= delta

    def set_rate(self, rate_per_min: float, capacity: float | None = None):
        self._refill()
        self.rate = rate_per_min / 60.0
        self.capacity = capacity if capacity is not None else rate_per_min
        self.level = min(self.level, self.capacity)

    def drain(self):
        """After a 429: assume the server's window is full."""
        self._refill()
        self.level = min(self.level, 0.0)


class TokenEstimator:
    """Billed tokens from a raw character-based estimate, corrected by each response's billed
    usage: one ratio per key (domain and request shape), an exponential moving average of
    billed/raw. Unknown keys start at ``prior`` (a 10% safety margin)."""

    def __init__(self, alpha: float = 0.3, prior: float = 1.1):
        self.alpha, self.prior = alpha, prior
        self.ratio: dict[str, float] = {}

    def estimate(self, raw: float, key: str) -> float:
        return raw * self.ratio.get(key, self.prior)

    def update(self, raw: float, key: str, billed: float):
        r = billed / max(raw, 1.0)
        old = self.ratio.get(key)
        self.ratio[key] = r if old is None else (1 - self.alpha) * old + self.alpha * r


def chars_per_token(domain: str) -> float:
    return 3.0 if domain == "multilingual" else 4.0


# --------------------------------------------------------------------------- quota parsing
def _duration_s(s) -> float | None:
    if s is None:
        return None
    m = re.fullmatch(r"\s*([\d.]+)s\s*", str(s))
    return float(m.group(1)) if m else None


def parse_quota(error_body) -> dict:
    """Read a 429 body (google.rpc status JSON) into {violations: [{metric, quota_id, value,
    per}], retry_s}. ``per`` is "minute", "day" or None. Tolerates the message-only form
    ("... limit: 20, model: ...")."""
    out = {"violations": [], "retry_s": None}
    if not isinstance(error_body, dict):
        return out
    err = error_body.get("error", error_body)
    for d in err.get("details", []) or []:
        t = d.get("@type", "")
        if t.endswith("QuotaFailure"):
            for v in d.get("violations", []) or []:
                qid = v.get("quotaId", "") or ""
                metric = v.get("quotaMetric", "") or ""
                val = v.get("quotaValue")
                per = ("minute" if "PerMinute" in qid else "day" if "PerDay" in qid else None)
                out["violations"].append({"metric": metric, "quota_id": qid,
                                          "value": int(val) if str(val or "").isdigit() else val,
                                          "per": per, "dimensions": v.get("quotaDimensions")})
        elif t.endswith("RetryInfo"):
            out["retry_s"] = _duration_s(d.get("retryDelay"))
    if not out["violations"]:
        msg = err.get("message", "") or ""
        m = re.search(r"limit:\s*(\d+)", msg)
        if m:
            per = "day" if "PerDay" in msg or "per day" in msg.lower() else (
                "minute" if "PerMinute" in msg or "per minute" in msg.lower() else None)
            out["violations"].append({"metric": None, "quota_id": None, "value": int(m.group(1)),
                                      "per": per, "dimensions": None})
    return out


def is_token_quota(v: dict) -> bool:
    s = f"{v.get('metric') or ''} {v.get('quota_id') or ''}".lower()
    return "token" in s


def seconds_to_pacific_midnight(now: dt.datetime | None = None, margin_s: float = 300) -> float:
    """Seconds until the daily quota resets (midnight Pacific) plus a margin."""
    now = now or dt.datetime.now(dt.UTC)
    local = now.astimezone(PACIFIC)
    nxt = (local + dt.timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return (nxt - local).total_seconds() + margin_s


def backoff_s(attempt: int, base: float = 4.0, cap: float = 120.0) -> float:
    """Exponential backoff for 5xx and unexplained 429s: 4, 8, 16, ... capped."""
    return min(cap, base * (2 ** max(0, attempt - 1)))


BILLING_WORDS = ("billing", "billable", "prepay", "credit", "payment", "paid tier")


def stop_reason(status, error_text: str | None, quota: dict | None) -> str | None:
    """Why the whole run must stop (billing or a free-tier refusal), or None.

    An ordinary free-tier 429 says "please check your plan and billing details", so the word
    alone on a 429 is not a sign. Signs: a 402; a 401/403 or other 4xx (not 400/404/429) that
    mentions billing; a 429 whose quota is not a free-tier quota (a paid key); a quota limit of 0
    (the model is not on the free tier for this key)."""
    t = (error_text or "").lower()
    if status == 402:
        return "HTTP 402"
    if status in (401, 403) or (isinstance(status, int) and 400 <= status < 500 and status not in (400, 404, 408, 429)):
        return f"HTTP {status}" + (" mentioning billing" if any(w in t for w in BILLING_WORDS) else "")
    if status == 429 and quota:
        for v in quota.get("violations", []):
            ident = f"{v.get('metric') or ''} {v.get('quota_id') or ''}".lower()
            if ident.strip() and "free" not in ident:
                return f"429 on a non-free-tier quota: {v.get('quota_id') or v.get('metric')}"
            if v.get("value") == 0:
                return f"429 with a quota limit of 0: {v.get('quota_id') or v.get('metric')}"
    return None
