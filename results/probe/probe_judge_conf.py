"""Follow-up probe: how can the baseline judge give a probability?

probe.py showed that gemini-3.5-flash-lite rejects response_logprobs ("Logprobs is not
enabled for this model"). This probe spends 3 calls (probe total 17):
  q1: gemini-2.5-flash-lite with logprobs (does an older Flash-Lite expose them?)
  q2: gemini-3.1-flash-lite with logprobs
  q3: gemini-3.5-flash-lite asked for a verbalized probability (0-100)
Same item and prompt as probe.py. Retries off; the key is never written.

  .cache/venv/bin/python results/probe/probe_judge_conf.py
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import probe as P  # noqa: E402  (reuses the item, prompt text and the key-safe save)

from google import genai  # noqa: E402
from google.genai import types  # noqa: E402

KEY = os.environ["GEMINI_API_KEY"]


def main() -> None:
    item = P.pick_item()
    text = P.render(item, False)
    client = genai.Client(api_key=KEY, http_options={"api_version": "v1beta",
                                                      "retry_options": {"attempts": 1}})
    letter = (P.INSTR + "\n\nAnswer with exactly one letter: A if Response A is better, "
              "B if Response B is better.\n\n")
    verbal = (P.INSTR + "\n\nReply with only an integer from 0 to 100: the probability, in percent, "
              "that Response A is better than Response B.\n\n")
    runs = [
        ("q1_judge_logprobs_2.5-flash-lite", "gemini-2.5-flash-lite", letter,
         {"response_logprobs": True, "logprobs": 5, "thinking_config": {"thinking_budget": 0}}),
        ("q2_judge_logprobs_3.1-flash-lite", "gemini-3.1-flash-lite", letter,
         {"response_logprobs": True, "logprobs": 5, "thinking_config": {"thinking_level": "MINIMAL"}}),
        ("q3_judge_verbalized_3.5-flash-lite", "gemini-3.5-flash-lite", verbal,
         {"thinking_config": {"thinking_level": "MINIMAL"}}),
    ]
    log = []
    for name, model, prompt, extra in runs:
        # The 2026-12-02 run also sent "temperature": 0.0 (kept in each record's config); 3.5
        # Flash-Lite ignores it (Gemini 3.6 release notes), so no sampling parameter is set here.
        cfg = {"max_output_tokens": 256, **extra}
        rec = {"probe": name, "model": model, "config": cfg}
        t0 = time.perf_counter()
        try:
            r = client.models.generate_content(model=model, contents=prompt + text,
                                               config=types.GenerateContentConfig(**cfg))
            rec.update(status=200, latency_ms=(time.perf_counter() - t0) * 1000,
                       response=r.model_dump(mode="json", exclude={"sdk_http_response"}, exclude_none=True))
        except Exception as e:
            rec.update(status=getattr(e, "code", "error"), latency_ms=(time.perf_counter() - t0) * 1000,
                       error=repr(e)[:3000])
        P.save(name, rec)
        log.append({"probe": name, "status": rec["status"], "ms": round(rec["latency_ms"], 1)})
    P.save("probe_judge_conf_log", {"n_calls": len(log), "calls": log})
    print(json.dumps(log, indent=1))


if __name__ == "__main__":
    main()
