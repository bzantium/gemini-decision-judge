# Notes

Working notes and plans. Not for readers; move to archive/ before the repo goes public if they
are noise.

## Environment

- `source scripts/env.sh` before any `uv` command: venv in `.cache/venv`, uv/pip/HF caches in `.cache/`.
- API key from `GEMINI_API_KEY` (set in the shell profile); never written to any file. Probe records
  are scanned for it before saving.
- SDK: `google-genai==3.6.1`. Decisions client: `client.decisions.create(model=..., input=...,
  questions=...)`, `http_options={"api_version": "v1beta", "retry_options": {"attempts": 1}}`
  (default is 4 retries on 408/409/429/5XX). The SDK ships `httpx2` and imports it as `httpx`.
- Data samples (not in git):
  - `.cache/data/helpsteer3/preference_validation.jsonl.gz` from
    https://huggingface.co/datasets/nvidia/HelpSteer3 (CC-BY-4.0), sha256
    `cd0d8b6efd7869a44c1b5ff91701232062555829b3c838abfd770d7dab6c7861`, 2,017 rows.
  - `.cache/data/mtbench/human.parquet` from
    https://huggingface.co/datasets/lmsys/mt_bench_human_judgments (CC-BY-4.0), sha256
    `4877bc46a40929f4082c3c79593700fb897b1d6c7f4c473032694a01322f5769`, 3,355 judgments.
  - RewardBench 2 (https://huggingface.co/datasets/allenai/reward-bench-2, ODC-BY): README only.

## Run harness (Phase 2, round 4)

- `bench/run.py --tag <tag> --exp <E1|E2|E5|E8|E3|E4_d1|E4_fl> [--smoke]`, chained by
  `scripts/run_all.sh` (D1: E1, E4_d1, E5; FL: E2, E8, E4_fl, E3; the two chains in parallel),
  started detached by `scripts/launch.sh`, watched with `scripts/status.sh <tag>`. A `STOP` file
  in the run folder stops every runner before its next request.
- One JSON line per request (successes and failures) in `results/raw/<tag>/<exp>.jsonl`; resume
  skips request ids with an `ok` record. Provenance per process in `<exp>.meta.jsonl`.
- Cap counter: every record of a model in every run folder plus the probes (D1 9 requests, FL 7),
  checked before each request; a 429 counts as a request with 0 tokens, a 5xx/timeout with its
  estimated tokens.
- D1 pacing: 180 RPM (burst 5) and a 40k TPM bucket that starts empty and may go negative; tokens
  estimated from characters plus about 40 + text/4 per question, corrected per (domain,
  condition) from `usage.total_input_tokens`. Short inputs carry a fixed overhead of a few hundred
  tokens (727 characters billed 714 tokens), so the first estimate of a new key is low until
  corrected.
- FL pacing: 10 RPM until a 429 says otherwise; per-minute limits set the rate to 80% of the
  quota value, a per-day limit makes the runner count its requests since midnight Pacific and
  sleep to the reset; every limit seen is appended to `results/raw/<tag>/fl_limits.jsonl`. A
  daily limit under 286 (E2's 2,000 requests in 7 days) writes `STOP`.
- Stop signs (write `STOP`): HTTP 402; 401/403 or other unexpected 4xx; a 429 whose quota id is
  not a free-tier quota, or a quota value of 0. An ordinary free-tier 429 says "check your plan
  and billing details", so that phrase alone is not treated as a sign.
- FL request: `response_mime_type=application/json` with a JSON schema (`better` enum A/B, `p_a`
  integer 0-100), `thinking_level=MINIMAL`, `max_output_tokens=1024` as a runaway bound; no
  sampling parameters.
- MTB rendering: turn-1 items as HS3 (first user turn, then each model's answer); turn-2 items
  put the first user turn in the conversation and each model's first answer, the second user turn
  and its second answer in its response block, so both judges see the same three-part input.
- E1 sends the 100 E5 pairs first, so E5's 12 h gate (from E1's last first-order call on those
  pairs) starts early; E4_d1 runs in the gap. E1/E2 cannot interleave by day as the plan hoped:
  D1 finishes E1 in about 80 minutes while FL is paced by its daily limit.
- Flash-Lite responses carry `x-gemini-service-tier: standard`, as the 2026-12-02 probes on this
  free key did; it names the processing tier (standard, flex, priority), not a billing tier. D1
  responses have no such header.

### Flash-Lite free-tier limits observed

- Smoke (2026-12-02 23:54-23:57 UTC, 20 requests at 10 RPM): no 429, so no limit seen yet.
- Full run: see `results/raw/free-2026-12-03/fl_limits.jsonl` (filled on the first 429).

## Parked threads

### Other Gate 0 candidates (2026-12-03, `~/project/ideas/post-2026-12-03.md`)

- **Candidate 1. Zero-TIM (bitwise trainer/sampler logprob match) on one TPU v5e chip, and its cost.**
  Tunix 0.1.8; needs a Colab v5e-1 and Python 3.12+. Own post for RL-on-TPU readers.
- **Candidate 3. Where agentic video understanding saves tokens on free-tier models.** Needs to
  confirm agentic video is enabled for free-tier keys. Own post for Gemini API developers.
- **Candidate 4. Local EmbeddingGemma 2 vs Gemini Embedding 2 for video and audio search.**
  Needs CC-licensed media with labels. Own post.
- **Candidate 5. What serves on one v5e chip today (vLLM TPU serving matrix).** Lower novelty.

### RewardBench 2 as a best-of-4 choice question

- **Seen so far:** nothing run; the set is ODC-BY with one chosen and three rejected responses per prompt.
- **Next experiment:** a 4-option `choice` question per prompt, accuracy vs the published
  RewardBench 2 leaderboard.
- **Why parked:** its labels are correctness-constructed, not human preferences, so it does not
  answer this post's calibration-against-humans question.
- **Own post?** Possibly, as "Decision 1 on RewardBench 2" for reward-model readers.

### Decision 1 as the reward in an actual RL run

- **Seen so far:** nothing.
- **Next experiment:** best-of-n reranking or a short GRPO run with D1 P(A) as the reward.
- **Why parked:** needs a trainable policy and accelerator time; this post measures the signal, not its use in training.
- **Own post?** Yes, a follow-up if the signal turns out calibrated.

### Pointwise scoring: Decision 1 as a reward model on single responses

- **Seen so far:** nothing run; every planned measurement is pairwise (plan review P1, P1-15).
- **Next experiment:** 200 of the 1,000 E1 pairs, each response scored alone with one
  `score` (or `noul` "Is this response helpful and correct?") question; pair preference from the
  difference (and a Bradley-Terry sigmoid of it); accuracy, AUROC and ECE next to pairwise E1 on
  the same pairs (about 400 D1 calls).
- **Why parked:** the promise is narrowed to a pairwise judge; reward
  models and best-of-n rerankers that score one response at a time are a different use.
- **Own post?** Possibly, together with the RL-run thread, for reward-model readers.

### Packing several pairs into one input (old E6)

- **Seen so far:** nothing run. The Decisions API asks many questions about one shared input, so
  judging many pairs per request means packing K pairs into one input with one question per pair.
- **Next experiment:** 200 HS3 pairs, both orders, K = 1, 2, 5, 20 pairs per input in one packed
  format (K=1 in the same format as the control), positions shuffled, groups capped at 45k tokens;
  mean abs change of P(A), accuracy and Brier vs K=1 (about 700 D1 calls).
- **Why parked:** the post tests same-input companion questions (E5); packing is a
  different request design and would read as a detour from "can you trust it, and is it cheaper"
  (round 3 slimming).
- **Own post?** Possibly, with throughput, as "judging 1,000 pairs per request".

### MT-Bench tie and split items

- **Seen so far:** nothing run; 561 of the 1,814 MTB items have no majority under the plan's rule.
- **Next experiment:** D1 P(A) on those items in both orders (about 1,100 calls); does it sit near
  0.5 where humans are genuinely split?
- **Why parked:** not in the promise or H1-H5, and no section of the post uses it (plan review P1,
  P1-27).
- **Own post?** No; a paragraph in a follow-up at most.

## Settings facts from the plan review

- `gemini-3.5-flash-lite` ignores `temperature`, `top_p` and `top_k`
  (https://aistudio.google.com/docs/whats-new-gemini-3.6); its default `thinking_level` is
  `minimal`. The run code sends no sampling parameters. The 2026-12-02 probes sent
  `temperature=0.0` (kept in each record's `config`).
- HS3 non-tie validation pairs are consensus-filtered: annotator share preferring A is 0 or 1 on
  every one of the 1,920 pairs (computed from the cached file).
- One Decision 1 request with 1,000 questions (51,385 input tokens) is accepted on the free tier
  above the 50k TPM (`results/probe/p11_big_999.json`).

- 2026-12-03: the user confirmed the project `the API project` has no billing account linked, so the `x-gemini-service-tier: standard` header on Flash-Lite responses is a processing tier, not billing; no spend is possible.

## Flash-Lite free-tier limit (observed 2026-12-03)

- First 429 at 2026-12-03T00:49:26Z after ~494 requests: `GenerateRequestsPerDayPerProjectPerModel-FreeTier` = **500 requests/day** for gemini-3.5-flash-lite (`results/raw/free-2026-12-03/fl_limits.jsonl`). No per-minute limit was hit at 10 RPM. Resets at midnight Pacific (08:00 UTC).
- At 500/day the full FL plan (3,300) would take ~6.6 days. Applied the cut list pre-agreed at Gate A (`results/raw/free-2026-12-03/plan_override.json`): E4_fl to the first 200 of the 400 MT-Bench items (still paired with D1), E3 dropped. E2 (body) stays at all 1,000 pairs. FL total 2,600; expected to finish around 2026-12-06 evening KST.
- 2026-12-03: the user confirmed the cut list ("축소안대로 진행해").
