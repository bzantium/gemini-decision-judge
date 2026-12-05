# Brief

- **Topic:** Can you trust Gemini Decision 1's probabilities (the Decisions API, released
  2026-11-11) as a pairwise judge, and is it a better deal than prompting Gemini 3.5 Flash-Lite?
  Measured on public human preference labels: calibration and accuracy, order swap, whether an
  answer stays the same beside other questions, and cost per verdict on a free key.
- **Environment:** a free-tier Gemini API key (public models only, `GEMINI_API_KEY`), the public
  `google-genai` 3.6.1 SDK from PyPI, a local CPU WSL machine for analysis. No accelerator needed.
  Free tier only: anything billable stops the run and asks. Google may use free-tier prompts, so
  only public CC-BY data (HelpSteer3, MT-Bench) and synthetic filler text are sent.
- **Reader:** ML engineers who run pairwise LLM-as-judge evals or train with pairwise AI feedback
  (RLAIF, pairwise reward models, DPO-style preference labeling). They know preference data,
  position bias and why judges must be calibrated; they know the Gemini API in outline but have
  not used the Decisions API.
- **Promise:** (revised 2026-12-03 after E1/E2, approved by the author) On 1,000 HelpSteer3
  preference pairs, Gemini Decision 1 judges as accurately and as well calibrated as a prompted
  Flash-Lite judge, but it flips with response order less often, gives the same answer every time
  (bitwise, alone or beside 999 other questions), and costs about 3x less per verdict, so it is the
  steadier and cheaper pairwise judge. Original promise ("better calibrated, or not") kept in the
  journal entry of this date; H1 is reported as a tie, not dropped.
- **Main question:** Can you trust Decision 1's probabilities as a pairwise judge, and is it a
  better deal than prompting Flash-Lite?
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
    multilingual), CC-BY-4.0. Only the three annotations that agree most are released and
    disagreeing pairs were filtered out (dataset README), so on the 1,920 non-tie validation pairs
    every annotator prefers the same response: the labels are consensus-filtered.
  - Gemini 3.6 release notes, https://aistudio.google.com/docs/whats-new-gemini-3.6 : from Gemini
    3.6 Flash and Gemini 3.5 Flash-Lite on, `temperature`, `top_p` and `top_k` are deprecated and
    ignored; 3.5 Flash-Lite's default `thinking_level` is `minimal`.
- **What this post adds:** an independent calibration measurement of Decision 1 on public human
  labels with named metrics (Brier, ECE, reliability diagram), the first look at it as a pairwise
  judge against the cheaper-model baseline Google names, a direct test of the "independent
  questions" claim (up to 999 companion questions) and of repeat-call determinism (not stated by
  the vendor), and cost per verdict and
  pairs per day on a free key from measured usage tokens.
- **Probe results** (2026-12-02 UTC, 18 calls, all in `results/probe/`, scripts
  `probe.py`, `probe_judge_conf.py` and `probe_big_request.py`, call logs `probe_log.json`,
  `probe_judge_conf_log.json` and `p11_big_log.json`):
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
    true, but each question's instructions and criteria are counted (about 50 tokens per short
    filler question).
  - **A 1,000-question request runs on the free tier:** the probe pair with the choice question
    plus 999 short `noul` fillers was accepted (200) on the first try, billed 51,385 input tokens
    (above the 50,000 TPM limit, so one oversized request is admitted), took 1,610 ms client side
    (`server-timing` 1,267 ms), and its `pref_choice` probabilities were bitwise identical to the
    choice-alone request (`p11_big_999.json`, `p11_big_log.json`; 1 request).
  - **The baseline judge has no logprobs:** `gemini-3.5-flash-lite` and `gemini-3.1-flash-lite`
    return 400 "Logprobs is not enabled for this model" (`p7_*`, `q2_*`); `gemini-2.5-flash-lite`
    is "no longer available to new users" (`q1_*`). Asked for a verbalized probability, 3.5
    Flash-Lite answered "100" on the probe pair (`q3_*`). Its one-letter verdict was A, B on swap,
    A on repeat (`p7b`, `p8`, `p9`); 471 prompt tokens, 1 output token, no thought tokens reported
    at `thinking_level=MINIMAL`. (These probes also sent `temperature=0.0`, which 3.5 Flash-Lite
    ignores; the runs send no sampling parameters.)
  - **Latency from this machine:** tiny request 261-287 ms client side, `server-timing` 249-279
    ms; the 1.8k-character pair 403-499 ms over raw HTTP (server 395-436 ms; `p1`, `p3`, `p4`) and 988 ms
    through the SDK (server 470 ms; `p2`); 100 questions 471 ms (server 481
    ms). No rate-limit headers are exposed on either API (`headers` in each file).
  - **Rate limits:** Decision 1 free tier is 200 RPM, 50,000 TPM, 10,000 RPD per project (rate
    limits page; RPD resets at midnight Pacific). The docs list **no free-tier numbers for
    Flash-Lite**; they are only visible in AI Studio. This is the pacing unknown for the plan.
  - **SDK default retries:** the Decisions client retries 408/409/429/5XX up to 4 times by default
    (`_gaos/decisions.py`); every run sets `retry_options={"attempts": 1}` so call counts and
    latencies are real.
  - **What changed in this brief because of the probes:** (1) the baseline judge's confidence
    comes from verbalized probability and from sampling (k samples of its default setting), not
    logprobs; (2) "batched with other questions" can only mean other questions on the same
    input, so the independence test uses same-input companions, and judging many pairs per
    request would be a separate experiment (packing pairs into one input, parked in round 3); (3) the cost claim is
    tested per verdict from measured usage, because question tokens are billed and the probe
    pair gives about 2.6x, not 5x (544 tokens at $0.10/M vs 471 in + 1 out at $0.30/M and
    $2.50/M); (4) latency is recorded client side and from the `server-timing` header, since
    this machine is far from the US region the vendor numbers come from (round 3: per-call
    latency is a repo check only); (5) the 999-companion
    case stays as planned, since one such request is accepted on the free tier.
- **Narrative style:** Comparison (the same judging task done two ways on the same pairs: a model
  that returns probabilities vs a prompted generating judge), because the reader leaves with a
  decision: whether to hand pairwise verdicts to Decision 1. Each section answers the question the
  one before raises: are the numbers honest; are they about the content or the position; are they
  about this pair or about what else is in the request (which says whether several questions
  about one pair can share a request); then what that costs. How a Decisions request is shaped is explained where it is first needed (one
  paragraph in section 1, the shared input and billed questions in section 4), not as its own
  section.
- **Hypotheses:** (all probabilities clipped to [0.01, 0.99]; paired bootstrap 95% CIs over pairs;
  renumbered in round 3, old H7 is H5; old H5 packing parked, H6 latency dropped, H8 replication now
  the E4 check in `docs/checks.md`)
  - H1 (calibration): Decision 1's `choice` probability that A is better, averaged over both
    orders, has ECE (15 equal-width bins) at most 0.05 against the HelpSteer3 majority label
    (consensus-filtered), and a lower Brier score than the Flash-Lite judge's verbalized
    probability on the same pairs. False if the bootstrap 95% CI of Decision 1's ECE lies above
    0.05, or the CI of the Brier difference (D1 minus FL) lies above 0; inconclusive on the second
    part if that CI contains 0.
  - H2 (accuracy): Decision 1's agreement with the human majority is within 3 points of the
    Flash-Lite judge's (both order-averaged), tested as an equivalence (TOST style). Supported if
    the paired-bootstrap 95% CI of the difference lies inside [-3, +3] points; false if it lies
    entirely outside; inconclusive otherwise.
  - H3 (order): Decision 1's verdict flips on order swap less often than Flash-Lite's. False if
    its flip rate is equal or higher (paired test on the same pairs). Flash-Lite's flip rate is read
    against its own repeat-disagreement rate (E8 check).
  - H4 (independence and determinism): a question's answer is bitwise identical whether asked
    alone, with 99 unrelated or 99 related questions, or with 999 unrelated ones. False if any of the 100 test items (30 for the 999-question case)
    differs at all while the back-to-back repeat of the alone request is bitwise identical; if that
    repeat itself differs, companion effects are judged against it as the noise floor.
  - H5 (cost): one Decision 1 verdict with its probability is at least 2.5x cheaper than one
    Flash-Lite verdict with its probability at `thinking_level=MINIMAL`, at paid-tier list prices
    from measured usage tokens (output and thought tokens included). List prices bound the ratio
    near 3x for equal input tokens, so the vendor's "nearly 5x" is framed against that bound.
    False if the median per-pair ratio is below 2.5. Reported per call and per order-averaged pair.
- **Structure:**

  | # | section | its one point (and the question it hands to the next section) | words |
  |---|---|---|---:|
  | 1 | A judge that answers in probabilities | Decision 1 returns a probability per option instead of text; one paragraph on the request; what I ran (1,000 HelpSteer3 pairs, both judges, both orders); TL;DR. Hands on: are those probabilities honest? | 400 |
  | 2 | Are the probabilities honest? | Brier, ECE and the reliability diagram (main figure) for both judges, accuracy next to them and the longer-wins baseline in one sentence; labels are consensus-filtered. Hands on: honest about the content, or about which response came first? | 650 |
  | 3 | Swap the responses | flip rate of each judge on the same pairs. Hands on: is the answer about this pair, or about what else is in the request? | 400 |
  | 4 | Alone or beside 999 others | one input with many questions; the answer is bitwise the same alone, beside 99 related questions on the same pair; 99 and 999 unrelated fillers test the vendor's "independent questions" claim. Hands on: so several criteria about one pair can share a request (packing many pairs into one input was not tested, one limitation sentence); what does a verdict cost? | 450 |
  | 5 | What a verdict costs | $ per verdict from usage tokens (questions are billed) and pairs per day on a free key, for both judges | 400 |
  | 6 | When to hand the verdict to Decision 1 | the decision in one table, where it breaks, then the "How it was measured" note: two or three sentences in total, at most one per check (FL's repeat noise, sampled confidence, MT-Bench expert votes, single-order and Platt-fit numbers), linking `docs/checks.md` in the repo | 400 |

- **One post or a series:** one post (about 2,700 prose words).
- **Title candidates:**
  1. "A Judge That Never Writes a Token: Gemini Decision 1 on Human Preference Pairs" (recommended)
  2. "Is Gemini Decision 1 a Calibrated Pairwise Judge?"
  3. "Probabilities Instead of Verdicts: Testing Gemini Decision 1 as an LLM Judge"
  4. "Same Answer Alone or Beside 999 Others"
- **Cover idea:** the relation: one input fans out to many questions and comes back as
  probabilities, against a judge that has to write its verdict token by token. Message line (not
  the title): "one pass, probabilities out". Picture ideas: (a) a single input block fanning out
  into many short probability bars; (b) a reliability diagram's diagonal with points hugging or
  leaving it; (c) a mirrored A/B pair with a swap arrow and two bars that should match; (d) a
  balance scale with probability weights; (e) a token stream next to a single bar. Draw (a), (b), (c).
- **Out of scope:** training a policy with Decision 1 as the reward (an RL run); pointwise
  scoring of single responses (parked in `docs/notes.md`); packing several pairs into one input
  (parked); MT-Bench tie and split items (parked); RewardBench 2's best-of-4 format (parked);
  Flash-Lite with more thinking (one limitation sentence: MINIMAL is its default); question
  wording sensitivity (one fixed wording); latency (per-call latency in `docs/checks.md` only);
  per-domain results; multimodal judging; paid tiers and any spend; judges from other vendors and
  stronger Gemini models.
- **Companion repo:** `gemini-decision-judge`, private GitHub repo `bzantium/gemini-decision-judge` (approved at Gate A).
- **Published:** 2026-12-05 15:00 KST, https://bzantium.github.io/posts/gemini-decision-judge/ ; **Announced:** 2026-12-05 on LinkedIn, https://www.linkedin.com/feed/update/urn:li:share:7534910142312751104/

## Gate A

- **Approved:** 2026-12-03. The user's answer: "Decision 1 진행해. 상한이나 이런건 모르겠고 하다가 막히면 말해" (go ahead with Decision 1; don't worry about the cap and such, tell me if you get stuck). Read as: the plan as proposed is approved; the proposed cap below is the working cap; public CC-BY data only; repo name as proposed. Anything billable, or a limit that blocks the plan, stops and asks.
- **Compute cap (working):** free tier only, USD 0; at most 5,000 Decision 1 requests and 12.5M
  input tokens, at most 5,000 Flash-Lite requests and 7M tokens (3,230 and 3,300 requests, about
  8.2M and 4.8M tokens planned, about 50% margin), over at most 7 calendar days. Anything billable,
  or a free-tier limit that forces more days, stops and asks. Details in `docs/plan.md`.
