# Gate A: Gemini Decision 1 as a pairwise judge

Full detail: `docs/brief.md`, `docs/plan.md`, `docs/ledger.md` (all under `/home/bzantium/project/gemini-decision-judge/`).

**Topic and promise.** Is Gemini Decision 1 (Decisions API, 2026-11-11) a calibrated, cheap pairwise judge or pairwise reward signal? On 1,920 HelpSteer3 pairs and 1,253 MT-Bench expert-judged items: its probabilities are (or are not) calibrated (Brier and ECE X vs a prompted Gemini 3.5 Flash-Lite judge's Y, paired on 993 and 400 of them), its verdict flips with response order Z% of the time, a question's answer is bitwise the same alone, beside 999 other questions and on a repeat call, and one verdict with its probability costs N times less than Flash-Lite's (list prices bound this near 3x, vs the vendor's "nearly 5x") with M pairs a day on a free key; so you can (or cannot) use it as a free-tier pairwise judge or pairwise reward signal, and here is where it breaks.

**Reader.** ML engineers running pairwise LLM-as-judge evals or pairwise AI feedback (RLAIF, pairwise reward models); know position bias and calibration, have not used the Decisions API.

**Narrative style.** Comparison (the same judging done two ways on the same pairs), with one explainer section up front on how a Decisions request is shaped.

| part | section | words |
|---|---|---:|
| question | A judge that never writes a token | 300 |
| explainer | One input, many questions, one pass | 450 |
| setup | About 3,000 pairs people already judged | 350 |
| difference 1 (core) | Agreement and calibration | 750 |
| difference 2 | Swap the responses | 400 |
| difference 3 | Alone, beside 999 others, and again tomorrow | 450 |
| difference 4 | What a verdict costs in time, tokens and quota | 400 |
| guide / ending | When to hand the verdict to Decision 1; what's left | 500 |

**Title candidates.** (1) "A Judge That Never Writes a Token: Gemini Decision 1 on Human Preference Pairs" (recommended); (2) "Is Gemini Decision 1 a Calibrated Pairwise Judge?"; (3) "Probabilities Instead of Verdicts: Testing Gemini Decision 1 as an LLM Judge"; (4) "Same Answer Alone or Beside 999 Others".

**Experiments** (D1 = Decision 1, FL = Flash-Lite; calls planned):
- E1: D1 on all 1,920 HS3 non-tie pairs x 2 orders: accuracy, Brier, ECE, AUROC, Platt fit, flip rate, per domain, length baseline (D1 3,840).
- E2: FL on 993 stratified HS3 pairs x 2 orders, paired with E1 (FL 1,986).
- E3: FL sampled confidence, 100 pairs x 2 orders x 10 samples, reusing E2/E8 (FL 1,600).
- E4: MT-Bench replication, D1 on 1,253 items, FL on 400, next to Zheng et al.'s GPT-4 numbers (D1 2,506, FL 800).
- E5: independence and determinism: alone, back-to-back repeat, +9/+99/+99 related/+999 companions, renamed keys, repeat 12 h apart; D1 wording spread (D1 830).
- E6: packing K = 1, 2, 5, 20 pairs per input (D1 700).
- E7: latency, 4 input sizes x 1/10/100 questions, round-robin; cost per verdict; pairs per day (D1 144).
- E8: FL plain repeat on 100 pairs x 2 orders, noise floor for its flip rate (FL 200).
- E9: FL with `thinking_level=medium`, 200 pairs x 2 orders (FL 400).
- E10: FL on two paraphrased wordings, 100 pairs x 2 orders; D1's ride in E5 (FL 400).
- E11: human ceiling from 961 MT-Bench multi-judge items (0 calls).

**Proposed cap.** Free tier only, USD 0. Decision 1: at most 12,500 requests and 28M input tokens (8,020 and ~18.5M planned). Flash-Lite: at most 7,500 requests and 12M tokens (5,386 and ~8.5M planned). At most 7 calendar days (FL needs ~5.4 days at an assumed 1,000 RPD; D1 2 days). Cut list if FL's RPD is lower: E9, E10's FL arm, E3 to 5 samples, E4's FL arm to 250 (FL 3,286).

**Repo.** `gemini-decision-judge`, local now; a private GitHub repo after approval.

**Out of scope.** An RL run with D1 as reward; pointwise scoring (parked); MT-Bench tie/split items (parked); multimodal; paid tiers; other vendors' judges and stronger Gemini judges; latency at 1,000 questions.

**Probe results** (18 calls, `results/probe/`):
- D1 works on this free key via HTTP and SDK, returns per-option probabilities (`p1_decision_three_types.json`, `p2_decision_sdk_repeat.json`).
- Probe pair: D1 picked the human-preferred response in both orders, P = 0.859 / 0.874 (`p4_decision_swapped.json`).
- Same `choice` answer bitwise alone, with 2, 99 and 999 companions, and on an SDK repeat (`p1`, `p2`, `p3`, `p5`, `p11_big_999.json`).
- One 1,000-question request is accepted: 51,385 input tokens (above the 50k TPM), 1,610 ms client, 1,267 ms server (`p11_big_999.json`).
- Questions are billed: 544 / 820 / 5,485 input tokens for 1 / 3 / 100 questions (`p3`, `p1`, `p5`); about 2.6x cheaper than FL on the probe pair.
- FL 3.5 and 3.1 reject logprobs (`p7_*`, `q2_*`); 2.5 is closed to new users (`q1_*`); verbalized probability was "100" (`q3_*`).
- Latency from this machine: 261-287 ms tiny request, 403-499 ms on the pair over raw HTTP (`p1`, `p3`, `p4`; 988 ms through the SDK, `p2`), 471 ms with 100 questions (`p6_*`, `p5`).

**Review summary.** 5 lenses, 36 findings merged to 29 gaps; all 25 high/medium confirmed by skeptics, 4 lows kept unverified; all folded in (ledger P1-1..P1-29: 25 done, 2 parked, 1 dropped with a reason, 1 open until the run harness is built; P1-1 settled by the big-request probe).

**Questions for the user.**
- (a) Is the cap above OK (12,500 D1 / 7,500 FL requests, 28M / 12M tokens, USD 0, 7 days)?
- (b) What free-tier RPD and RPM does AI Studio show for `gemini-3.5-flash-lite` on your project? The schedule and cut list depend on it.
- (c) The free tier lets Google use the prompts, so only public CC-BY data (HelpSteer3, MT-Bench) is sent. OK?
- (d) Is `gemini-decision-judge` the right repo name?
