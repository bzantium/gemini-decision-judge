# Gate A: Gemini Decision 1 as a pairwise judge

Full detail: `docs/brief.md`, `docs/plan.md`, `docs/checks.md`, `docs/ledger.md` (all under `/home/bzantium/project/gemini-decision-judge/`).

**Question.** Can you trust Gemini Decision 1's probabilities as a pairwise judge, and is it a better deal than prompting Gemini 3.5 Flash-Lite?

**Promise (original; revised 2026-12-03, see brief.md).** On 1,000 HelpSteer3 preference pairs, Gemini Decision 1's probabilities are (or are not) better calibrated than a prompted Flash-Lite judge's, flip with response order less (or more) often, stay bitwise the same beside 999 other questions, and cost N times less per verdict with M pairs a day on a free key, so it is (or is not) the better deal as a pairwise judge.

**Reader.** ML engineers running pairwise LLM-as-judge evals or pairwise AI feedback; know position bias and calibration, have not used the Decisions API.

**Narrative style.** Comparison (the same judging done two ways on the same pairs); each section answers the question the one before raises.

| # | section | one point | words |
|---|---|---|---:|
| 1 | A judge that answers in probabilities | what it returns, what I ran, TL;DR | 400 |
| 2 | Are the probabilities honest? | Brier, ECE, reliability diagram, accuracy, vs Flash-Lite | 650 |
| 3 | Swap the responses | flip rate of each judge | 400 |
| 4 | Alone or beside 999 others | bitwise the same, so several questions about one pair can share a request | 450 |
| 5 | What a verdict costs | $ per verdict, pairs per day free | 400 |
| 6 | When to hand the verdict to Decision 1 | decision, where it breaks, "How it was measured" note linking the repo | 400 |

**Title candidates.** (1) "A Judge That Never Writes a Token: Gemini Decision 1 on Human Preference Pairs" (recommended); (2) "Is Gemini Decision 1 a Calibrated Pairwise Judge?"; (3) "Probabilities Instead of Verdicts: Testing Gemini Decision 1 as an LLM Judge"; (4) "Same Answer Alone or Beside 999 Others".

**Experiments** (D1 = Decision 1, FL = Flash-Lite; calls planned):
- E1 `body`: D1 on 1,000 random HS3 pairs x 2 orders: Brier, ECE, accuracy, flip rate, length baseline (D1 2,000).
- E2 `body`: FL on the same pairs x 2 orders (FL 2,000).
- E5 `body`: alone, back-to-back repeat, +99 unrelated, +99 related, +999 (30 pairs), 12 h repeat (reuses E1), on 100 pairs (D1 430).
- E7 `body`: $ per verdict and pairs per day from E1/E2 usage (0 calls).
- E8 `repo`: FL plain repeat, noise floor for its flip rate (FL 200).
- E3 `repo`: FL sampled confidence, 100 pairs x 5 samples (FL 300).
- E4 `repo`: 400 MT-Bench expert-judged items, both judges, both orders (D1 800, FL 800).
- E12 `repo`: single-order, AUROC, Platt fit, latency from E1/E2 records (0 calls).
- Cut or parked: packing pairs (parked), latency grid, FL medium thinking, wording, MT-Bench ceiling, per-domain.

**Proposed cap.** Free tier only, USD 0. Decision 1: at most 5,000 requests and 12.5M input tokens (3,230 and ~8.2M planned). Flash-Lite: at most 5,000 requests and 7M tokens (3,300 and ~4.8M planned). At most 7 days (FL ~3.3 days at an assumed 1,000 RPD; D1 2 days). If FL's RPD is under ~500: E4's FL arm to 200, then drop E3 (FL 2,600).

**Repo.** `gemini-decision-judge`, local now; a private GitHub repo after approval.

**Out of scope.** An RL run; pointwise scoring, packing many pairs into one input, MT-Bench tie/split items, RewardBench 2 best-of-4 (parked); FL with more thinking; wording sensitivity; latency; per-domain results; multimodal; paid tiers; other vendors' judges and stronger Gemini models.

**Probe results** (18 calls, `results/probe/`):
- D1 works on this free key via HTTP and SDK and returns per-option probabilities (`p1_decision_three_types.json`, `p2_decision_sdk_repeat.json`).
- Same `choice` answer bitwise alone, with 2, 99 and 999 companions, and on an SDK repeat (`p1`, `p2`, `p3`, `p5`, `p11_big_999.json`); the 1,000-question request (51,385 tokens) is accepted.
- Questions are billed: 544 / 820 / 5,485 input tokens for 1 / 3 / 100 questions; about 2.6x cheaper than FL on the probe pair.
- FL 3.5 and 3.1 reject logprobs (`p7_*`, `q2_*`); verbalized probability was "100" (`q3_*`).

**Review summary.** Plan review: 29 gaps (ledger P1-1..P1-29). Round 3 slimmed the plan to one story; each gap now ends as a body item, a repo check, parked or dropped (ledger `where` and `status`).

**Questions for the user.**
- (a) Is the cap above OK (5,000 D1 / 5,000 FL requests, 12.5M / 7M tokens, USD 0, 7 days)?
- (b) What free-tier RPD and RPM does AI Studio show for `gemini-3.5-flash-lite` on your project?
- (c) Only public CC-BY data (HelpSteer3, MT-Bench) is sent, since the free tier lets Google use prompts. OK?
- (d) Is `gemini-decision-judge` the right repo name?
