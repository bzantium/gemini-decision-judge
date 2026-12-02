"""P11 probe (plan review P1, decision 1): how many companion questions fit in one free-tier request?

One HelpSteer3 non-tie pair (the probe item from probe.py) with the choice question plus N short
noul fillers of the same shape as p5. About 50 input tokens per filler (p3 vs p5), so N = 999 is
about 50k tokens, the Decision 1 free-tier TPM. Try N = 999; if rejected, 700, then 500. After the
first accepted N below a rejected one, one more request bisects upward. At most 4 requests, 65 s
apart (one TPM window). Retries off; the key is read from GEMINI_API_KEY and never written.

  .cache/venv/bin/python results/probe/probe_big_request.py
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import probe as P  # noqa: E402  (same item, render, question text and key-safe save)

from google import genai  # noqa: E402

KEY = os.environ["GEMINI_API_KEY"]
MAX_REQUESTS = 4
WAIT_S = 65


def questions(n_fillers: int) -> dict:
    qs = {"pref_choice": P.Q_CHOICE}
    for k in range(n_fillers):
        qs[f"f{k:03d}"] = {"type": "noul", "instructions":
                           f"Does Response {'A' if k % 2 else 'B'} contain at least {k + 1} sentences?"}
    return qs


def send(client: genai.Client, text: str, n: int) -> dict:
    qs = questions(n)
    rec = {"probe": f"p11_big_{n}", "time_utc": dt.datetime.now(dt.UTC).isoformat(),
           "model": P.DECISION_MODEL, "transport": "google-genai SDK", "google-genai": genai.__version__,
           "n_fillers": n, "n_questions": len(qs), "input_chars": len(text),
           "filler_template": "Does Response {A|B} contain at least {k+1} sentences?"}
    t0 = time.perf_counter()
    try:
        raw = client.decisions.with_raw_response.create(model=P.DECISION_MODEL, input=text, questions=qs)
        ms = (time.perf_counter() - t0) * 1000
        body = raw.parse().model_dump(mode="json", by_alias=True)
        ans = body.get("answers") or {}
        rec.update(accepted=True, status=raw.status_code, latency_ms=ms,
                   headers=P.scrub_headers(raw.headers), usage=body.get("usage"),
                   n_answers=len(ans), pref_choice=ans.get("pref_choice"),
                   p3_pref_choice_alone=json.loads((P.OUT / "p3_decision_choice_alone.json").read_text())
                   ["response"]["answers"]["pref_choice"]["probabilities"])
    except Exception as e:  # keep the rejection: status, message, headers
        ms = (time.perf_counter() - t0) * 1000
        resp = getattr(e, "raw_response", None)
        rec.update(accepted=False, status=getattr(e, "status_code", None), latency_ms=ms,
                   error_type=type(e).__name__, error_message=str(e)[:3000],
                   error_body=(getattr(e, "body", "") or "")[:5000],
                   headers=P.scrub_headers(resp.headers) if resp is not None else None)
    P.save(rec["probe"], rec)
    print(json.dumps({k: rec.get(k) for k in ("probe", "accepted", "status", "latency_ms", "usage",
                                               "error_message")}, default=str)[:800])
    return rec


def main() -> None:
    item = P.pick_item()
    text = P.render(item, False)
    client = genai.Client(api_key=KEY, http_options={"api_version": "v1beta",
                                                      "retry_options": {"attempts": 1}})
    plan = [999, 700, 500]
    log, rejected_above = [], None
    while plan and len(log) < MAX_REQUESTS:
        n = plan.pop(0)
        if log:
            time.sleep(WAIT_S)
        rec = send(client, text, n)
        log.append({"n_fillers": n, "accepted": rec["accepted"], "status": rec["status"],
                    "latency_ms": round(rec["latency_ms"], 1),
                    "input_tokens": (rec.get("usage") or {}).get("total_input_tokens")})
        if rec["accepted"]:
            if rejected_above is not None and len(log) < MAX_REQUESTS:
                plan = [(n + rejected_above) // 2]  # one upward bisection step
                rejected_above = None
            else:
                break
        else:
            rejected_above = n
    P.save("p11_big_log", {"item_index": item["index"], "n_requests": len(log), "requests": log})
    print(json.dumps(log, indent=1))


if __name__ == "__main__":
    main()
