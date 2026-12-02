# Brief

- **Topic:** Is Gemini Decision 1 (the Decisions API, released 2026-11-11) a calibrated, cheap
  pairwise judge or reward signal? Measured on public human preference labels against a prompted
  Gemini 3.5 Flash-Lite judge: calibration, accuracy, order swap, whether answers stay the same
  when a question is asked alone or with many others (and across repeat calls), what happens when
  several pairs are packed into one request, and latency and cost per judged pair.
- **Environment:** a free-tier Gemini API key (public models only, `GEMINI_API_KEY`), the public
  `google-genai` 3.6.1 SDK from PyPI, a local CPU WSL machine for analysis. No accelerator needed.
  Free tier only: anything billable stops the run and asks.
- **Reader:** ML engineers who run LLM-as-judge evals or train with AI feedback (RLAIF, reward
  models, best-of-n reranking). They know preference data, position bias and why judges must be
  calibrated; they know the Gemini API in outline but have not used the Decisions API.
- **Promise:** On about 2,000 human-labeled preference pairs, Gemini Decision 1's probabilities
  are (or are not) calibrated (ECE X against Flash-Lite's Y), its verdict flips with response
  order Z% of the time, a question's answer is bitwise the same alone, beside 999 other questions
  and on a repeat call, and it judges a pair for N times less than a prompted Flash-Lite judge, so
  you can (or cannot) use it as a free-tier judge or reward signal, and here is where it breaks.
- **Main question:** Can a model that answers with probabilities instead of text replace a
  prompted LLM judge, and are those probabilities worth trusting as a reward?
- **Prior work:**
  - Google blog, "Gemini Decisions API: Fast, calibrated multimodal decisions" (2026-11-11),
    https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/ :
    claims "the lowest calibration error" on an unnamed suite (agent routing, reasoning, ranking,
    multimodal) without naming the metric, 150-250 ms end to end for contexts up to 16K, latency
    "nearly flat from 1 to 100 questions", up to 1,000 "independent questions", nearly 5x cheaper
    than Gemini 3.5 Flash-Lite. Judging and reward models are not named as uses.
  - Decisions API guide, https://aistudio.google.com/docs/decisions-api : questions "can't see
    each other, and adding or removing one doesn't change the other answers"; option keys are
    sorted alphabetically; determinism is not stated; calibration method not given.
  - API reference, https://aistudio.google.com/api-reference/decisions , model page
    https://aistudio.google.com/docs/models/gemini-decision-1 , rate limits
    https://aistudio.google.com/docs/rate-limits , pricing https://aistudio.google.com/docs/pricing ,
    changelog https://aistudio.google.com/docs/changelog , codelab
    https://codelabs.developers.google.com/getting-started-with-gemini-decisions-api (155-195 ms
    warm in Cloud Run us-central1).
  - Zheng et al., "Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena" (2023),
    https://arxiv.org/abs/2306.05685 : GPT-4 judge agreement with experts on par with
    human-human agreement; documents position bias; releases the MT-Bench human judgments used here.
  - Wang et al., "HelpSteer3-Preference" (2025), https://arxiv.org/abs/2505.11475 : 40k
    pairs with per-annotator preference strength in four domains (general, STEM, code,
    multilingual), CC-BY-4.0.
- **What this post adds:** an independent calibration measurement of Decision 1 on public human
  labels with a named metric (ECE, Brier, log loss, reliability diagram), the first look at it as
  a pairwise judge or reward against the cheaper-model baseline Google names, a direct test of the
  "independent questions" and repeat-call determinism claims, what packing several pairs into
  one shared input does (the only way to judge many pairs per request), and latency and cost per
  judged pair measured from a client, with usage tokens recorded per call.
- **Probe results** (2026-12-02 UTC, 17 calls, all in `results/probe/`, scripts `probe.py` and
  `probe_judge_conf.py`, call log `probe_log.json` and `probe_judge_conf_log.json`):
  - Decision 1 works on this free-tier key through raw HTTP (`POST /v1beta/decisions`) and the
    public SDK (`client.decisions.create`, `http_options={"api_version": "v1beta"}`)
    (`p1_decision_three_types.json`, `p2_decision_sdk_repeat.json`).
  - **Per-option probabilities are returned:** `choice` gives `probabilities` for every option,
    `score` gives per-level `probabilities` plus the expected `score` and `legend`, `noul` gives
    P(true) clamped to [0.01, 0.99]; `confidence` is the top outcome's probability. Calibration is
    measurable. Same shape in the SDK source (`google/genai/_gaos/types/decisions/*.py`).
  - On one HelpSteer3 validation pair (index 1109, humans: response 1 much better), Decision 1
    picked response 1 in both orders: P = 0.859 as A, 0.874 as B (`p4_decision_swapped.json`).
  - **Independence and determinism, one item:** the `choice` answer was bitwise identical alone,
    with 2 other questions, with 99 filler questions, and on a repeat call through the SDK
    (`p1`, `p2`, `p3`, `p5`); three repeats of a tiny request were identical (`p6_*`).
  - **Questions are billed:** usage was 544 input tokens for the choice question alone, 820 with
    three questions, 5,485 with 100 questions on the same input. "Shared input billed once" is
    true, but each question's instructions and criteria are counted.
  - **The baseline judge has no logprobs:** `gemini-3.5-flash-lite` and `gemini-3.1-flash-lite`
    return 400 "Logprobs is not enabled for this model" (`p7_*`, `q2_*`); `gemini-2.5-flash-lite`
    is "no longer available to new users" (`q1_*`). Asked for a verbalized probability, 3.5
    Flash-Lite answered "100" on the probe pair (`q3_*`). Its one-letter verdict at temperature 0
    was A, B on swap, A on repeat (`p7b`, `p8`, `p9`); 471 prompt tokens, 1 output token, no
    thought tokens reported at `thinking_level=MINIMAL`.
  - **Latency from this machine:** tiny request 261-287 ms client side, `server-timing` 249-279
    ms; the 1.8k-character pair 403-499 ms (server 395-436 ms); 100 questions 471 ms (server 481
    ms). No rate-limit headers are exposed on either API (`headers` in each file).
  - **Rate limits:** Decision 1 free tier is 200 RPM, 50,000 TPM, 10,000 RPD per project (rate
    limits page; RPD resets at midnight Pacific). The docs list **no free-tier numbers for
    Flash-Lite**; they are only visible in AI Studio. This is the pacing unknown for the plan.
  - **SDK default retries:** the Decisions client retries 408/409/429/5XX up to 4 times by default
    (`_gaos/decisions.py`); every run sets `retry_options={"attempts": 1}` so call counts and
    latencies are real.
  - **What changed in this brief because of the probes:** (1) the baseline judge's confidence
    comes from verbalized probability and from sampling (k samples at the default temperature),
    not logprobs; (2) "batched with other questions" can only mean other questions on the same
    input, so the independence test uses same-input companions, and judging many pairs per
    request is a separate experiment (packing pairs into one input, E5); (3) the cost claim is
    tested per judged pair from measured usage, because question tokens are billed and the probe
    pair gives about 2.6x, not 5x (544 tokens at $0.10/M vs 471 in + 1 out at $0.30/M and
    $2.50/M); (4) latency is reported client side and from the `server-timing` header, since
    this machine is far from the US region the vendor numbers come from.
- **Narrative style:** Comparison as the spine (the same judging task done two ways on the same
  pairs: a model that returns probabilities vs a prompted generating judge), with one explainer
  section borrowed up front for how a Decisions request is shaped, because the reader leaves with
  a decision (when to use Decision 1 as a judge or reward and when not), and the request shape
  (one input, many typed questions, one prefill, probabilities out) explains why independence,
  determinism and per-question billing behave as measured.
- **Hypotheses:**
  - H1 (calibration): Decision 1's `choice` probability that A is better, averaged over both
    orders, has ECE at most 0.05 against the HelpSteer3 human majority on non-tie pairs, and lower
    ECE than the Flash-Lite judge's best confidence (verbalized or sampled). False if the
    bootstrap 95% CI of Decision 1's ECE lies above 0.05, or its ECE is not lower than Flash-Lite's.
  - H2 (accuracy): Decision 1's agreement with the human majority is within 3 points of the
    Flash-Lite judge's (both order-averaged). False if the paired-bootstrap 95% CI of the
    difference excludes [-3, +3] points.
  - H3 (order): Decision 1's verdict flips on order swap less often than Flash-Lite's. False if
    its flip rate is equal or higher (paired test on the same pairs).
  - H4 (independence and determinism): a question's answer is bitwise identical whether asked
    alone or with 9, 99 or 999 other questions (unrelated, related or contradicting), whatever the
    question keys and order, and on repeat calls at least 12 hours apart. False if any of the 100
    test items (30 for the 999-question case) differs at all.
  - H5 (packing): packing K pairs into one shared input and asking one question per pair changes
    answers: at K=5 or more, the mean absolute change in P(A) vs one pair per request is above
    0.02 and accuracy drops. False if the change is at most 0.02 and accuracy stays within the
    single-pair CI.
  - H6 (latency): server-side latency at inputs up to 16K tokens is within 20% from 1 to 100
    questions, as claimed. False if the 100-question median is more than 1.2x the 1-question
    median at any input size.
  - H7 (cost): Decision 1 is at least 4x cheaper per judged pair than the Flash-Lite judge at
    paid-tier prices, from measured usage tokens. False if the median per-pair ratio is below 4
    (the probe pair suggests about 2.6x).
  - H8 (replication): the H1-H3 ordering between the two judges holds on a second dataset (MT-Bench
    expert human judgments) and in each HelpSteer3 domain. False if it reverses on MT-Bench or in
    two or more of the four domains.
- **Structure:**

  | part | section | job | words |
  |---|---|---|---:|
  | question | A judge that never writes a token | hook: a model that answers with probabilities; can it judge, and can you trust its numbers as a reward? what I ran; TL;DR | 300 |
  | shared model (explainer) | One input, many questions, one pass | how a Decisions request is shaped; probabilities per option; what that predicts (independence, determinism, billed questions); why the baseline has no logprobs | 450 |
  | setup | About 2,000 pairs people already judged | HelpSteer3 (four domains, per-annotator strength) and MT-Bench expert judgments; the question wording; the Flash-Lite judge; metrics; free tier only | 350 |
  | difference 1 (core) | Agreement and calibration | accuracy vs humans, ECE/Brier/log loss, reliability diagram (main figure), per-domain, MT-Bench replication, score question vs human strength | 700 |
  | difference 2 | Swap the responses | flip rate, P(A) shift, both judges | 400 |
  | difference 3 | Alone, beside 999 others, and again tomorrow | independence and repeat determinism (bitwise), then packing several pairs into one input | 450 |
  | difference 4 | What a judged pair costs in time and tokens | latency vs questions and input size (client and server), cost per pair from usage | 400 |
  | decision guide | When to hand the verdict to Decision 1 | if your judge does X, expect Y; where it breaks | 300 |
  | ending | What's left, code link, further reading | | 200 |

- **One post or a series:** one post (about 3,500 prose words).
- **Title candidates:**
  1. "A Judge That Never Writes a Token: Gemini Decision 1 on Human Preference Pairs" (recommended)
  2. "Is Gemini Decision 1 a Calibrated Judge?"
  3. "Probabilities Instead of Verdicts: Testing Gemini Decision 1 as an LLM Judge"
  4. "Same Answer Alone or Beside 999 Others"
- **Cover idea:** the relation: one input fans out to many questions and comes back as
  probabilities, against a judge that has to write its verdict token by token. Message line (not
  the title): "one pass, probabilities out". Picture ideas: (a) a single input block fanning out
  into many short probability bars; (b) a reliability diagram's diagonal with points hugging or
  leaving it; (c) a mirrored A/B pair with a swap arrow and two bars that should match; (d) a
  balance scale with probability weights; (e) a token stream next to a single bar; (f) a
  stopwatch over a fan of questions. Draw (a), (b), (c).
- **Out of scope:** training a policy with Decision 1 as the reward (an RL run); multimodal
  judging; paid tiers and any spend; judges from other vendors; prompt optimization of the
  question wording beyond one fixed wording and two paraphrases; RewardBench 2's best-of-4 format
  (parked in `docs/notes.md`); stronger Gemini models as judges.
- **Companion repo:** `gemini-decision-judge` (working name, local only, no remote until Gate A).
- **Published:** not yet; **Announced:** not yet

## Gate A

- **Approved:** pending
- **Compute cap (proposed):** free tier only, USD 0; at most 12,500 Decision 1 requests and
  7,500 Flash-Lite requests (8,386 and 4,790 planned, plus a ~50% margin), over at most 7
  calendar days. Anything billable, or a free-tier limit that forces more days, stops and asks. Details in
  `docs/plan.md`.
