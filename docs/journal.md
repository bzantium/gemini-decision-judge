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
  - Thresholds in H1 (ECE 0.05), H2 (3 points), H5 (0.02), H6 (1.2x), H7 (4x): picked before any
    full run, from what a practitioner would call "calibrated", "as good" and "flat", and from
    the vendor's "nearly 5x".
  - Flash-Lite free-tier limits are not in the docs; the plan assumes about 1,000 RPD and lists
    what to cut if it is lower.
- **Next:** plan review (stage `plan`, round 1), then Gate A.
