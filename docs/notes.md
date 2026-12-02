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
