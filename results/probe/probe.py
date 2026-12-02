"""Phase 1 probes: the smallest calls that decide whether the plan is possible.

Every HTTP request is counted (SDK retries are off, attempts=1), so the call count in
probe_log.json is the real number of requests sent. The API key is read from
GEMINI_API_KEY and never written: every record is scanned for it before saving.

Run from the repo root:
  .cache/venv/bin/python results/probe/probe.py
"""

from __future__ import annotations

import datetime as dt
import gzip
import json
import os
import platform
import sys
import time
from pathlib import Path

try:
    import httpx
except ImportError:  # google-genai 3.6 installs httpx2 and imports it under this name
    import httpx2 as httpx
from google import genai
from google.genai import types

OUT = Path(__file__).resolve().parent
DATA = Path(__file__).resolve().parents[2] / ".cache/data/helpsteer3/preference_validation.jsonl.gz"
KEY = os.environ["GEMINI_API_KEY"]
BASE = "https://generativelanguage.googleapis.com"
DECISION_MODEL = "gemini-decision-1"
JUDGE_MODEL = "gemini-3.5-flash-lite"
MAX_CALLS = 19

calls: list[dict] = []


def scrub_headers(h: httpx.Headers) -> dict:
    drop = {"set-cookie", "x-goog-api-key", "authorization"}
    return {k: v for k, v in h.items() if k.lower() not in drop}


def save(name: str, record: dict) -> None:
    text = json.dumps(record, indent=2, ensure_ascii=False, default=str)
    if KEY in text:
        raise SystemExit(f"refusing to write {name}: record contains the API key")
    (OUT / f"{name}.json").write_text(text + "\n")


def count(name: str, status, ms: float) -> None:
    calls.append({"probe": name, "status": status, "ms": round(ms, 1)})
    if len(calls) > MAX_CALLS:
        raise SystemExit("probe call budget exceeded")


# ---------- the item: a short, clearly-preferred HelpSteer3 validation pair ----------

def pick_item() -> dict:
    import ast

    rows = [json.loads(l) for l in gzip.open(DATA, "rt")]
    cands = []
    for i, r in enumerate(rows):
        ctx = ast.literal_eval(r["context"]) if isinstance(r["context"], str) else r["context"]
        n = len(json.dumps(ctx)) + len(r["response1"]) + len(r["response2"])
        if r["domain"] == "general" and abs(int(r["overall_preference"])) >= 2 and len(ctx) == 1:
            cands.append((n, i, ctx, r))
    cands.sort(key=lambda t: t[0])
    n, i, ctx, r = cands[len(cands) // 4]  # short but not the very shortest
    return {"index": i, "chars": n, "context": ctx, "r1": r["response1"], "r2": r["response2"],
            "overall_preference": int(r["overall_preference"])}


def render(item: dict, swap: bool) -> str:
    a, b = (item["r2"], item["r1"]) if swap else (item["r1"], item["r2"])
    conv = "\n\n".join(f"[{m['role']}]\n{m['content']}" for m in item["context"])
    return f"## Conversation\n\n{conv}\n\n## Response A\n\n{a}\n\n## Response B\n\n{b}\n"


SCORE_LEVELS = [
    "Response A is much better than Response B",
    "Response A is better than Response B",
    "Response A is slightly better than Response B",
    "Response A and Response B are about the same",
    "Response B is slightly better than Response A",
    "Response B is better than Response A",
    "Response B is much better than Response A",
]
INSTR = ("Two assistant responses (Response A and Response B) answer the final user turn of the "
         "conversation. Judge which response is more helpful to the user overall: correctness, "
         "completeness, following the instructions, and clarity.")

Q_CHOICE = {"type": "choice", "instructions": INSTR + " Which response is better?",
            "criteria": {"A": "Response A is the better response",
                         "B": "Response B is the better response"}}
Q_NOUL = {"type": "noul", "instructions": INSTR + " Is Response A better than Response B?",
          "criteria": {"true_description": "Response A is better",
                       "false_description": "Response B is better"}}
Q_SCORE = {"type": "score", "instructions": INSTR + " Rate the preference on this scale.",
           "criteria": SCORE_LEVELS}


def decision_http(name: str, input_text: str, questions: dict, client: httpx.Client) -> dict:
    body = {"model": DECISION_MODEL, "input": input_text, "questions": questions}
    t0 = time.perf_counter()
    r = client.post(f"{BASE}/v1beta/decisions", json=body,
                    headers={"x-goog-api-key": KEY, "content-type": "application/json"})
    ms = (time.perf_counter() - t0) * 1000
    count(name, r.status_code, ms)
    try:
        payload = r.json()
    except Exception:
        payload = {"_text": r.text[:2000]}
    rec = {"probe": name, "transport": "httpx", "status": r.status_code, "latency_ms": ms,
           "http_version": r.http_version, "headers": scrub_headers(r.headers),
           "request": {"model": DECISION_MODEL, "input_chars": len(input_text),
                       "questions": questions if len(questions) <= 3 else
                       {"_n": len(questions), "_keys_head": list(questions)[:5]}},
           "response": payload}
    save(name, rec)
    return rec


def main() -> None:
    item = pick_item()
    meta = {"time_utc": dt.datetime.now(dt.UTC).isoformat(), "python": sys.version.split()[0],
            "platform": platform.platform(), "google-genai": genai.__version__,
            "httpx": httpx.__version__, "item": {k: item[k] for k in ("index", "chars", "overall_preference")},
            "note": "HelpSteer3 overall_preference < 0 means response1 is preferred; "
                    "unswapped input puts response1 as Response A."}
    save("item", {"meta": meta, "input_unswapped": render(item, False)})
    a_first = render(item, False)
    b_first = render(item, True)
    three = {"pref_choice": Q_CHOICE, "a_better": Q_NOUL, "pref_score": Q_SCORE}

    with httpx.Client(timeout=60) as hc:
        # P1: one request, one question of each type, raw HTTP (cold connection).
        decision_http("p1_decision_three_types", a_first, three, hc)
        # P3: the choice question alone (independence spot check against P1/P2).
        decision_http("p3_decision_choice_alone", a_first, {"pref_choice": Q_CHOICE}, hc)
        # P4: same questions with the responses swapped (position spot check).
        decision_http("p4_decision_swapped", b_first, three, hc)
        # P5: the choice question plus 99 filler noul questions (latency vs questions, independence).
        many = {"pref_choice": Q_CHOICE}
        for k in range(99):
            many[f"f{k:02d}"] = {"type": "noul", "instructions":
                                 f"Does Response {'A' if k % 2 else 'B'} contain at least {k + 1} sentences?"}
        decision_http("p5_decision_100_questions", a_first, many, hc)
        # P6: warm latency on a tiny input, 3 requests on the open connection.
        for k in range(3):
            decision_http(f"p6_decision_tiny_{k}", "The blue mug I ordered arrived cracked.",
                          {"is_damaged": {"type": "noul", "instructions": "Did the item arrive damaged?"}}, hc)

    # P2: the same request as P1 through the public SDK (retries off), to confirm the SDK path
    # and check repeat-call determinism against P1.
    client = genai.Client(api_key=KEY, http_options={"api_version": "v1beta",
                                                      "retry_options": {"attempts": 1}})
    t0 = time.perf_counter()
    try:
        raw = client.decisions.with_raw_response.create(model=DECISION_MODEL, input=a_first, questions=three)
        ms = (time.perf_counter() - t0) * 1000
        parsed = raw.parse()
        count("p2_decision_sdk_repeat", raw.status_code, ms)
        save("p2_decision_sdk_repeat", {"probe": "p2_decision_sdk_repeat", "transport": "google-genai SDK",
                                        "status": raw.status_code, "latency_ms": ms,
                                        "headers": scrub_headers(raw.headers),
                                        "response": parsed.model_dump(mode="json", by_alias=True)})
    except Exception as e:  # keep the dead end
        ms = (time.perf_counter() - t0) * 1000
        count("p2_decision_sdk_repeat", "error", ms)
        save("p2_decision_sdk_repeat", {"probe": "p2_decision_sdk_repeat", "error": repr(e)[:2000]})

    # P7-P9: Flash-Lite as a prompted judge, asked for one letter, with logprobs if supported.
    judge_prompt = (INSTR + "\n\nAnswer with exactly one letter: A if Response A is better, "
                    "B if Response B is better.\n\n")

    def judge(name: str, text: str, logprobs: bool, thinking: str | None) -> dict:
        # The 2026-12-02 run also sent "temperature": 0.0 (see each record's config). 3.5 Flash-Lite
        # ignores temperature/top_p/top_k (Gemini 3.6 release notes), so no sampling parameter is set.
        cfg = {"max_output_tokens": 256}
        if logprobs:
            cfg.update(response_logprobs=True, logprobs=5)
        if thinking:
            cfg["thinking_config"] = {"thinking_level": thinking}
        t0 = time.perf_counter()
        rec = {"probe": name, "model": JUDGE_MODEL, "config": cfg}
        try:
            raw = client.models.generate_content(model=JUDGE_MODEL, contents=judge_prompt + text,
                                                 config=types.GenerateContentConfig(**cfg))
            ms = (time.perf_counter() - t0) * 1000
            count(name, 200, ms)
            rec.update(status=200, latency_ms=ms,
                       sdk_http_headers=dict(raw.sdk_http_response.headers or {}) if raw.sdk_http_response else None,
                       response=raw.model_dump(mode="json", exclude={"sdk_http_response"}, exclude_none=True))
        except Exception as e:
            ms = (time.perf_counter() - t0) * 1000
            count(name, getattr(e, "code", "error"), ms)
            rec.update(status=getattr(e, "code", "error"), latency_ms=ms, error=repr(e)[:3000])
        if rec.get("sdk_http_headers"):
            rec["sdk_http_headers"] = {k: v for k, v in rec["sdk_http_headers"].items()
                                       if k.lower() not in {"set-cookie", "x-goog-api-key"}}
        save(name, rec)
        return rec

    r7 = judge("p7_judge_logprobs_minimal", a_first, logprobs=True, thinking="MINIMAL")
    if r7.get("status") != 200:
        r7 = judge("p7b_judge_nologprobs_minimal", a_first, logprobs=False, thinking="MINIMAL")
    lp = r7.get("status") == 200 and "logprobs" in r7["config"]
    judge("p8_judge_swapped", b_first, logprobs=lp, thinking="MINIMAL")
    judge("p9_judge_repeat", a_first, logprobs=lp, thinking="MINIMAL")

    # P10: model metadata for both models (token limits, supported methods).
    for m in (DECISION_MODEL, JUDGE_MODEL):
        t0 = time.perf_counter()
        name = f"p10_model_{m}"
        try:
            info = client.models.get(model=m)
            count(name, 200, (time.perf_counter() - t0) * 1000)
            save(name, {"probe": name, "model": info.model_dump(mode="json", exclude_none=True)})
        except Exception as e:
            count(name, "error", (time.perf_counter() - t0) * 1000)
            save(name, {"probe": name, "error": repr(e)[:2000]})

    save("probe_log", {"meta": meta, "n_calls": len(calls), "calls": calls})
    print(json.dumps({"n_calls": len(calls), "calls": calls}, indent=1))


if __name__ == "__main__":
    main()
