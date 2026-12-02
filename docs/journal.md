# Journal

## Round 0: intake, 2026-12-03

- **Ran:** repo from the research-repo template (pipeline test: 3 passed); venv and caches under
  `.cache/` (`source scripts/env.sh`); `google-genai==3.6.1` (latest on PyPI, 2026-11-18) and
  `pyarrow` added. No prior post on the blog uses the Gemini API, so nothing to build on or repeat.
- **Compute:** 0 API calls.
- **Review:** none (intake).
- **Decisions:**
  - Public SDK and public docs only (Gemini API docs, changelog, Google blog 2026-11-11, codelab,
    API reference); request and response shapes checked against the installed SDK source.
  - Datasets: HelpSteer3-Preference validation (CC-BY-4.0, per-annotator strengths, four
    domains) as the primary set, MT-Bench human judgments (CC-BY-4.0, expert labels) as the
    second; RewardBench 2 (ODC-BY) has correctness-constructed labels and a best-of-4 format, so
    it is not a human-preference set for this question; parked. Samples downloaded to
    `.cache/data/` only (sha256 in `docs/notes.md`).
  - `scripts/check_secrets.sh` now skips `.cache/` (it scanned the venv).
- **Next:** probes.

## Round 1: plan, 2026-12-03

- **Ran:** probes P1-P10 and Q1-Q3 (`results/probe/`), 17 API calls in total: 8 Decision 1 (all 200),
  7 Flash-Lite generateContent (two 400s for logprobs, one 404 for 2.5 Flash-Lite), 2 models.get.
- **Compute:** 17 calls (total 17 of a proposed 20,000-call cap; by thread: probes 17). USD 0.
- **Review:** not yet; plan review runs next (orchestrator).
- **Decisions:**
  - Decision 1 works on this key and returns per-option probabilities, so the calibration
    promise stands.
  - The baseline judge's confidence is verbalized plus sampled (E3), because 3.5 and 3.1
    Flash-Lite reject logprobs and 2.5 Flash-Lite is closed to new users; this is the closest
    practitioners can get on this API.
  - "Batched with other questions" can only mean same-input questions; judging many pairs per
    request needs packing pairs into one input, a separate experiment (E6). Both kept, because
    a reader asking "can I judge 1,000 pairs per call?" needs the second.
  - Cost is tested per judged pair from usage tokens (H7), since the probe shows question tokens
    are billed (544 vs 820 vs 5,485 input tokens for 1, 3, 100 questions).
  - Thresholds in H1 (ECE 0.05), H2 (3 points), H5 (0.02), H6 (1.2x), H7 (4x; 2.5x per verdict since round 2): picked before any
    full run, from what a practitioner would call "calibrated", "as good" and "flat", and from
    the vendor's "nearly 5x".
  - Flash-Lite free-tier limits are not in the docs; the plan assumes about 1,000 RPD and lists
    what to cut if it is lower.
- **Next:** plan review (stage `plan`, round 1), then Gate A.

## Round 2: plan review P1, 2026-12-03

- **Ran:** probe P11 (`results/probe/probe_big_request.py`, sent 2026-12-02 23:13 UTC): one Decision 1 request with the probe
  pair, `pref_choice` and 999 short `noul` fillers. Accepted on the first try (200), 51,385 input
  tokens, 1,610 ms client, `server-timing` 1,267 ms, `pref_choice` bitwise equal to the
  choice-alone answer (`p11_big_999.json`, `p11_big_log.json`). The fallback sizes (700, 500)
  were not needed.
- **Compute:** 1 call (total 18 API calls of the proposed cap of 12,500 Decision 1 + 7,500
  Flash-Lite requests; by thread: probes 18). USD 0.
- **Review:** 5 lenses (promise, method, coverage, feasibility, scope), 36 findings merged to 29
  gaps; all 25 high/medium confirmed by skeptics (by verdict severity 8 high, 15 medium, 2
  lowered to low), 0 refuted; the 4 lows kept unverified. Ledger P1-1..P1-29.
- **Decisions:**
  - The 999-companion promise and E5(f) stay, since the API admits one ~51k-token request on the
    free tier; E7's 1,000-question column is cut anyway (it serves no hypothesis); the token
    bucket sends an oversized request alone after an idle minute.
  - Flash-Lite runs with no sampling parameters (3.5 Flash-Lite ignores them); E3 is more samples
    of the E2 setting, E8 its repeat noise floor, E9 `thinking_level=medium`. Probe code no
    longer sets temperature.
  - HS3 labels are consensus-filtered: soft label and HS3 ceiling dropped; ceiling and
    per-judgment calibration from MT-Bench multi-judge items.
  - H1 decided on paired Brier, H2 three-outcome equivalence, H5 against K=1 packed, H7 rewritten
    to "at least 2.5x per verdict" (list prices bound it near 3x), H8 "reverses" defined.
  - E2 stays at 993 pairs, not 1,920: all pairs would put FL at 7,240 calls, no margin under 7,500
    and over 7 days at 1,000 RPD. H2 may end inconclusive.
  - `a_better` removed; E10 folded into E5(d) for D1 (thread T6 closed), FL arm +400; E5 noise
    floor +100 D1; E6 K=1 +400 D1; E4 keeps D1 on all 1,253 MTB majority items (the MTB rule
    defined: more than half of all votes, ties counted).
  - Promise narrowed to a pairwise judge and pairwise reward signal; pointwise scoring and MTB
    tie/split items parked in `docs/notes.md`.
  - New totals: D1 8,020 calls / ~18.5M tokens, FL 5,386 calls / ~8.5M tokens, both inside the
    proposed cap (12,500 / 28M and 7,500 / 12M).
- **Next:** Gate A (`docs/gate_a.md`).
