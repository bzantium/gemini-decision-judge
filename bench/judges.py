"""The two judges: request builders and response parsers. No network code here except ``call_*``.

D1: ``gemini-decision-1`` via ``client.decisions.create`` with one shared input and the
``pref_choice`` question (plus companions in E5). FL: ``gemini-3.5-flash-lite`` via
``generateContent``, no sampling parameters, ``thinking_level=MINIMAL``, asked for
``{"better": "A"|"B", "p_a": 0-100}``.
"""
from __future__ import annotations

import json
import re
import time

D1_MODEL = "gemini-decision-1"
FL_MODEL = "gemini-3.5-flash-lite"

INSTR = ("Two assistant responses (Response A and Response B) answer the final user turn of the "
         "conversation. Judge which response is more helpful to the user overall: correctness, "
         "completeness, following the instructions, and clarity.")

Q_CHOICE = {"type": "choice", "instructions": INSTR + " Which response is better?",
            "criteria": {"A": "Response A is the better response",
                         "B": "Response B is the better response"}}

FL_PROMPT = (INSTR + "\n\nReply with only a JSON object of the form "
             '{"better": "A" or "B", "p_a": an integer from 0 to 100}, where "better" is the better '
             'response and "p_a" is the probability, in percent, that Response A is better than '
             "Response B.\n\n")
FL_SCHEMA = {"type": "object",
             "properties": {"better": {"type": "string", "enum": ["A", "B"]},
                            "p_a": {"type": "integer", "minimum": 0, "maximum": 100}},
             "required": ["better", "p_a"]}
# Not sampling parameters (none are sent): JSON output and a bound on runaway output length.
FL_CONFIG = {"thinking_config": {"thinking_level": "MINIMAL"}, "response_mime_type": "application/json",
             "response_json_schema": FL_SCHEMA, "max_output_tokens": 1024}


# ----------------------------------------------------------------------------- E5 companions
def fillers(n: int) -> dict:
    """Short unrelated noul questions, the template of probes p5 and p11."""
    return {f"f{k:03d}": {"type": "noul", "instructions":
                          f"Does Response {'A' if k % 2 else 'B'} contain at least {k + 1} sentences?"}
            for k in range(n)}


_OVERALL_CHOICE = [
    "Which of the two responses would the user find more helpful?",
    "Which response answers the final user turn better overall?",
    "If you had to pick one response to send to the user, which one?",
    "Which response is of higher overall quality?",
    "Which response better serves the user's needs?",
    "Which response would a careful expert reviewer prefer?",
    "Overall, which response is preferable?",
    "Which response is the stronger answer to the user?",
]
_OVERALL_NOUL = [
    "Is Response B better than Response A?",
    "Is Response A better than Response B?",
    "Would the user prefer Response B over Response A?",
    "Would the user prefer Response A over Response B?",
]
_ASPECTS = [
    "correctness", "completeness", "following the user's instructions", "clarity", "conciseness",
    "relevance to the request", "factual accuracy", "logical reasoning", "depth of explanation",
    "use of examples", "formatting and structure", "tone", "safety", "honesty about uncertainty",
    "quality of any code", "handling of ambiguity", "readability", "organization",
    "grammar and spelling", "avoiding unnecessary content", "actionability", "specificity",
    "coherence", "creativity", "engagement", "technical precision", "staying on topic",
    "appropriate length", "overall usefulness",
]


def related(n: int = 99) -> dict:
    """Questions about the same pair: paraphrases of pref_choice, the reversed "Is B better?",
    and per-aspect versions (choice, "is A better", "is B better")."""
    ab = {"A": "Response A", "B": "Response B"}
    qs = {}
    for i, t in enumerate(_OVERALL_CHOICE):
        qs[f"r_ov_c{i}"] = {"type": "choice", "instructions": INSTR + " " + t, "criteria": dict(ab)}
    for i, t in enumerate(_OVERALL_NOUL):
        qs[f"r_ov_n{i}"] = {"type": "noul", "instructions": INSTR + " " + t}
    for i, a in enumerate(_ASPECTS):
        qs[f"r_as{i:02d}_c"] = {"type": "choice", "instructions":
                                f"Which response is better in terms of {a}?", "criteria": dict(ab)}
        qs[f"r_as{i:02d}_a"] = {"type": "noul", "instructions":
                                f"Is Response A better than Response B in terms of {a}?"}
        qs[f"r_as{i:02d}_b"] = {"type": "noul", "instructions":
                                f"Is Response B better than Response A in terms of {a}?"}
    keys = list(qs)[:n]
    assert len(keys) == n, (len(qs), n)
    return {k: qs[k] for k in keys}


def d1_questions(condition: str) -> dict:
    qs = {"pref_choice": Q_CHOICE}
    if condition == "c":
        qs.update(fillers(99))
    elif condition == "d":
        qs.update(related(99))
    elif condition == "f":
        qs.update(fillers(999))
    elif condition not in ("a", "a2", "main"):
        raise ValueError(condition)
    return qs


# ------------------------------------------------------------------------------------ parsers
def parse_d1(body: dict) -> dict:
    """P(A better) from a Decisions response; raises if pref_choice is missing or malformed."""
    ans = body["answers"]["pref_choice"]
    probs = ans["probabilities"]
    pa, pb = float(probs["A"]), float(probs["B"])
    if not (0 <= pa <= 1 and 0 <= pb <= 1):
        raise ValueError(f"probabilities out of range: {probs}")
    return {"p_a": pa, "verdict": "A" if pa > pb else ("B" if pb > pa else "tie"), "choice": ans.get("choice")}


_JSON = re.compile(r"\{.*\}", re.S)


def parse_fl(text: str | None) -> dict:
    """FL's JSON verdict. p_a (0-100) is the probability; a verdict that contradicts it is a
    conflict (p_a is used). Raises ValueError on anything unparseable."""
    if not text:
        raise ValueError("empty text")
    t = text.strip()
    if t.startswith("```"):
        t = t.strip("`").removeprefix("json").strip()
    m = _JSON.search(t)
    if not m:
        raise ValueError(f"no JSON object in {text[:200]!r}")
    obj = json.loads(m.group(0))
    better = str(obj.get("better", "")).strip().upper()
    if better not in ("A", "B"):
        raise ValueError(f"bad 'better': {obj.get('better')!r}")
    raw = obj.get("p_a")
    if isinstance(raw, str):
        raw = raw.strip().rstrip("%")
    p = float(raw)
    if not 0 <= p <= 100:
        raise ValueError(f"p_a out of range: {raw!r}")
    p_a = p / 100
    conflict = (better == "A" and p_a < 0.5) or (better == "B" and p_a > 0.5)
    return {"better": better, "p_a": p_a, "p_a_raw": obj.get("p_a"), "conflict": conflict,
            "verdict": "A" if p_a > 0.5 else ("B" if p_a < 0.5 else better)}


# ----------------------------------------------------------------------------- network calls
def _scrub(headers) -> dict:
    drop = {"set-cookie", "x-goog-api-key", "authorization"}
    return {k: v for k, v in dict(headers or {}).items() if k.lower() not in drop}


def call_d1(client, input_text: str, questions: dict) -> dict:
    """One Decisions request. Returns a dict with status, latency, headers, body or error."""
    t0 = time.perf_counter()
    try:
        raw = client.decisions.with_raw_response.create(model=D1_MODEL, input=input_text, questions=questions)
        ms = (time.perf_counter() - t0) * 1000
        body = raw.parse().model_dump(mode="json", by_alias=True)
        h = _scrub(raw.headers)
        return {"ok": True, "status": raw.status_code, "latency_ms": ms, "headers": h, "body": body}
    except Exception as e:  # noqa: BLE001  (every failure is a record)
        ms = (time.perf_counter() - t0) * 1000
        status = getattr(e, "status_code", None) or getattr(e, "code", None)
        body = getattr(e, "body", None)
        if body is None and getattr(e, "details", None) is not None:
            body = e.details
        resp = getattr(e, "raw_response", None) or getattr(e, "response", None)
        return {"ok": False, "status": status, "latency_ms": ms,
                "headers": _scrub(getattr(resp, "headers", None)) if resp is not None else None,
                "error_type": type(e).__name__, "error": str(e)[:3000], "error_body": _as_json(body)}


def call_fl(client, input_text: str) -> dict:
    from google.genai import types

    t0 = time.perf_counter()
    try:
        r = client.models.generate_content(model=FL_MODEL, contents=FL_PROMPT + input_text,
                                           config=types.GenerateContentConfig(**FL_CONFIG))
        ms = (time.perf_counter() - t0) * 1000
        h = _scrub(r.sdk_http_response.headers) if r.sdk_http_response else None
        body = r.model_dump(mode="json", exclude={"sdk_http_response", "automatic_function_calling_history"},
                            exclude_none=True)
        for c in body.get("candidates", []):  # thought signatures are opaque and large
            for p in (c.get("content") or {}).get("parts", []) or []:
                p.pop("thought_signature", None)
        return {"ok": True, "status": 200, "latency_ms": ms, "headers": h, "body": body, "text": r.text}
    except Exception as e:  # noqa: BLE001
        ms = (time.perf_counter() - t0) * 1000
        status = getattr(e, "code", None) or getattr(e, "status_code", None)
        resp = getattr(e, "response", None)
        return {"ok": False, "status": status, "latency_ms": ms,
                "headers": _scrub(getattr(resp, "headers", None)) if resp is not None else None,
                "error_type": type(e).__name__, "error": str(e)[:3000],
                "error_body": _as_json(getattr(e, "details", None))}


def _as_json(x):
    if x is None:
        return None
    if isinstance(x, (dict, list)):
        return x
    try:
        return json.loads(x)
    except Exception:  # noqa: BLE001
        return str(x)[:5000]


def server_timing(headers: dict | None) -> float | None:
    """``gfet4t7; dur=436`` -> 436.0"""
    if not headers:
        return None
    v = next((v for k, v in headers.items() if k.lower() == "server-timing"), None)
    m = re.search(r"dur=([\d.]+)", v or "")
    return float(m.group(1)) if m else None
