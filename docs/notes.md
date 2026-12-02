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
