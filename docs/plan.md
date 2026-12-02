# Experiment plan

Two judges on the same pairs. **D1** is `gemini-decision-1` through `POST /v1beta/decisions` with
one shared input (the conversation, then "Response A", then "Response B") and two questions:
`pref_choice` (choice, options `A`/`B`) and `pref_score` (score, 7 levels from "A much better" to
"B much better", the HelpSteer3 scale). **FL** is `gemini-3.5-flash-lite` through
`generateContent` with its default sampling (no `temperature`, `top_p` or `top_k` is sent: they
are ignored on this model, Gemini 3.6 release notes) and `thinking_level=MINIMAL` (its default),
asked for JSON `{"better": "A"|"B", "p_a": 0-100}`: a forced verdict plus a verbalized
probability (logprobs are not available on this model, `results/probe/p7_*`). FL's probability is
`p_a`; when `p_a` contradicts its own `better` field, `p_a` is used and the conflicts are counted
and reported. Both judges see the same text and the same instruction sentence. Every pair is asked
in both orders. SDK retries are off; every call's status, latency, `server-timing` and usage
tokens are saved through `bench/harness.py`.

Data: **HS3** = HelpSteer3-Preference validation split (CC-BY-4.0), the 1,920 non-tie pairs
(general 915, code 432, multilingual 330, STEM 243); label = sign of `overall_preference`. The
labels are consensus-filtered: only the three most-agreeing annotations are released and on every
non-tie pair all annotators prefer the same response, so HS3 has no soft label and no human
ceiling, and H1 on HS3 is calibration against consensus-filtered labels. **MTB** = MT-Bench human
judgments (CC-BY-4.0), 1,814 (question, model pair, turn) items; the majority rule (in code) is
"more than half of all votes, tie votes counted", which gives 1,253 items with a majority (616
turn 1, 637 turn 2), 647 of them from a single judge (the single-judge share is reported next to
every MTB number). The 961 MTB items with two or more votes give the human ceiling (no calls);
the 606 of them that have a majority (and so are in E4) give a per-judgment calibration (each
human vote as a label). MTB tie and split items are parked
(`docs/notes.md`).

Metrics (all probabilities clipped to [0.01, 0.99]; 1,000-sample bootstrap 95% CIs over pairs,
paired between judges): accuracy vs the human majority; Brier score and log loss (the primary,
binning-free D1-vs-FL comparison, and what H1's "lower than FL" clause is decided on); binary ECE
of P(A better) with 15 equal-width bins for E1/E2 and 5 for E3; reliability diagram; AUROC; ECE
and Brier after Platt scaling fit on a random 50% split and scored on the other half. Each is
reported single-order (each order alone, and one random order per pair) next to order-averaged.
Order: flip rate (verdict changes with order), mean P(first position) shift. Length: the
longer-wins baseline (by characters it agrees with the HS3 majority on about 58% of the 1,920 pairs, 57.9-58.0%
depending on how equal lengths count; also per domain), each
judge's agreement with "longer", accuracy split by whether the human-preferred response is longer.
D1's P(A) clamps are recorded (`noul` is clamped to [0.01, 0.99]; `choice` is not documented as
clamped).

| id | question (hypothesis) | serves | thread | setup | metric | repeats | API calls (est.) | status |
|---|---|---|---|---|---|---:|---:|---|
| E1 | H1, H2, H3, H8: D1 accuracy, calibration and order on HS3 | "Agreement and calibration" (core figure), "Swap the responses", per-domain table | T1 | D1, all 1,920 HS3 non-tie pairs x 2 orders, `pref_choice` + `pref_score` per request | accuracy, Brier, log loss, ECE, AUROC, Platt-fit ECE/Brier, reliability, single-order and order-averaged; flip rate; per domain; `pref_score` vs human strength (Spearman); length analysis | 1 per order (determinism tested in E5) | D1 3,840 | open |
| E2 | H1, H2, H3, H8: FL judge on the same pairs (the obvious baseline) | same sections, the comparison column | T1 | FL, stratified 993 HS3 pairs (all 243 STEM, 250 each of general, code, multilingual; includes the E3, E5 and E8 pairs) x 2 orders; D1 results restricted to the same pairs for paired comparison. 993, not 1,920, keeps FL under its cap, so H2 may end inconclusive | same as E1; verbalized-probability calibration; `p_a`/`better` conflicts | 1 per order | FL 1,986 | open |
| E3 | H1: is FL's calibration only bad because verbalized confidence is a weak method? (skeptic's first question) | "Agreement and calibration", the fair-baseline paragraph | T1 | FL at the E2 setting, 100 stratified pairs x 2 orders x 10 samples; the E2 and E8 calls are samples 1 and 2, so 8 new per order; confidence = share of samples for A | paired Brier and log loss vs E1/E2 on the same 100 pairs (primary); ECE with 5 bins | 10 samples | FL 1,600 | open |
| E4 | H8: does it replicate on expert labels? | "Agreement and calibration", replication paragraph | T1 | D1 on all 1,253 MTB majority items x 2 orders (same request as E1); FL on 400 of them x 2 orders | accuracy, Brier, ECE, flip rate, paired with D1 on the 400; per-judgment agreement without ties, turn 1 and turn 2 separately, next to Zheng et al. Table 5a (GPT-4 vs human 66%/85%, human-human 63%/81%, first turn; S1 counts inconsistent votes as ties; cited, not re-run); per-judgment ECE on the 606 multi-judge majority items | 1 per order | D1 2,506; FL 800 | open |
| E5 | H4: is a question's answer the same alone, beside N others, and on a repeat call? Plus D1's wording sensitivity (E10) | "Alone, beside 999 others, and again tomorrow"; wording caveat in "Agreement and calibration" | T3 | the 100 E3 pairs (inside E2), first order: (a) `pref_choice` alone; (a') (a) repeated back to back, interleaved with the other conditions (noise floor); (b) +9 and (c) +99 unrelated filler questions; (d) +99 related ones (the two E10 paraphrases of `pref_choice`, other paraphrases, and the reversed question "Is B better?"); (e) keys renamed and question order shuffled; (f) +999 short fillers on 30 pairs (one such request was accepted, `results/probe/p11_big_999.json`); (g) the E1 request repeated 2x, at least 12 h apart, on the same 100 | bitwise equality of `probabilities` against (a), max abs difference if not, read against (a) vs (a'); for the E10 paraphrases: accuracy and Brier spread across 3 wordings, mean abs P(A) change; (a) usage is D1's per-verdict cost basis for H7 | 1 per condition, (a) twice, 2 repeats for (g) | D1 830 | open |
| E6 | H5: what does packing several pairs into one input do? (the only way to judge many pairs per request) | same section, second half | T4 | 200 HS3 pairs, both orders: K = 1, 2, 5, 20 pairs per input in one packed format, one `choice` question per pair ("In pair k, which response is better?"), positions shuffled; groups capped at 45k tokens | mean abs change of P(A), accuracy and Brier vs K=1 in the same format (paired bootstrap); tokens per pair | 1 | D1 700 | open |
| E7 | H6, H7: latency vs questions per request and input size; cost per verdict; pairs per day on a free key | "What a verdict costs in time, tokens and quota" | T5 | D1: input 128, 1k, 4k, 16k tokens (synthetic filler plus one HS3 pair) x 1, 10, 100 short noul questions; 2 warm-ups per cell discarded, then 10 round-robin rounds (one call per cell per round), the same pacing gap before every call, one connection. Cost per verdict from E5(a) choice-only usage and E2 usage on the same 100 pairs at paid list prices ($0.10/M for D1; $0.30/M in, $2.50/M out incl. thoughts for FL, pricing page 2026-12-03); E1 request and E9 as separate lines. Free tier: one row per judge, pairs per minute and per day from measured tokens per request and observed limits (FL's from AI Studio or the first 429) | client ms (median, min-max) and `server-timing` ms; 100q/1q `server-timing` ratio with bootstrap CI; $ per verdict per judge, one call and order-averaged; pairs/min and pairs/day | 10 timed | D1 144 | open |
| E8 | H3, H4 for FL: how often does FL's own verdict change on a plain repeat? | "Swap the responses" (FL's flip rate against its repeat noise); one sentence in "Alone, beside 999 others..." | T3 | FL repeat of the E2 requests on the 100 E3 pairs, both orders | verdict and `p_a` agreement; repeat-disagreement rate (noise floor for H3) | 1 repeat | FL 200 | open |
| E9 | H2, H3, H7: does more FL thinking change the comparison? (skeptic: MINIMAL thinking is a strawman) | "Agreement and calibration", one paragraph; cost line | T1 | FL with `thinking_level=medium` (`max_output_tokens` raised), 200 stratified pairs (inside E2) x 2 orders | accuracy, Brier, ECE, flip rate, thought tokens, latency and $ per verdict vs E2 | 1 | FL 400 | open |
| E10 | H1, H2: how much does the answer depend on the question wording? | "Agreement and calibration", caveat paragraph | T1 | D1: the two paraphrases ride in E5(d) (no calls here; first order only, asked as companions, so the D1 spread is read as a standalone answer only if H4 holds). FL: the same two paraphrased instruction texts on the same 100 E3 pairs x 2 orders | accuracy and Brier spread across 3 wordings; mean abs P(A) change, both judges compared on the first order, FL also order-averaged | 1 | FL 400 | open |
| E11 | context for H1/H2: how well do humans agree with each other? | "Agreement and calibration", the ceiling line | T1 | no API calls: MTB items with 2 or more judges (961), leave-one-out agreement of each vote with the others' majority (HS3 has no ceiling, its labels are consensus-filtered) | agreement ceiling | n/a | 0 | open |

Status: `open`, `running`, `done` (with the results.md section), `dropped` (with a reason),
`parked`, `needs approval`.

## What a skeptical expert asks first, and where it is answered

- The obvious baseline judge: E2 (Google's own named comparison model, prompted the standard way).
- "Verbalized confidence is a strawman": E3 (sampled confidence, scored with Brier) and E9 (more
  thinking).
- Order swap: every E1, E2, E4 pair runs in both orders; flip rate is a headline metric, and
  single-order numbers sit next to order-averaged ones.
- "It just prefers the longer answer": the longer-wins baseline and length split (E1/E2, no calls).
- A second dataset and domain: E4 (MT-Bench, expert votes) and E1/E2 per HS3 domain (general,
  STEM, code, multilingual).
- Nondeterminism and repeat calls: E5(a') and E5(g) for D1, E8 for FL.
- "Batching" means two things here; both are tested: same-input companion questions (E5) and
  several pairs packed into one input (E6, against K=1 in the same format).
- "Calibrated but useless for ranking", "a Platt fit fixes it": AUROC and Platt-fit ECE/Brier (E1).
- How it compares with a strong judge: Zheng et al.'s GPT-4 agreement on MT-Bench, cited (E4).
- Prompt sensitivity: E10 (D1 inside E5(d), FL separately).
- Human ceiling: E11 (MT-Bench).

## Budget (free tier only, USD 0)

Measured basis: a rendered HS3 non-tie pair is 5,906 characters on average with its context
(5,819 without the headers; code 7,305, multilingual 4,231); at 4 characters per token (3 for
multilingual, which tokenizes worse) that is about 1,540 tokens. A short filler question costs
about 51 input tokens (`results/probe/p5`, `p11_big_999`: 51,385 tokens for the probe pair plus
1,000 questions), a full judging question about 140. So an E1 request is about 1,820 tokens, a
choice-only request about 1,680, an MTB request about 1,050, an FL request about 1,630 in and 20
out (`p7b`: 471 prompt tokens on a 1,807-character pair). D1 has no `countTokens`
(`p10_model_gemini-decision-1.json`), so the rate limiter estimates tokens from characters per
domain and corrects from each response's `usage.total_input_tokens`.

| model | experiment | calls | tokens (est.) |
|---|---|---:|---:|
| gemini-decision-1 | E1 | 3,840 | 7.0M |
| | E4 | 2,506 | 2.6M |
| | E5 (incl. 30 x ~52k for (f)) | 830 | 5.2M |
| | E6 | 700 | 2.7M |
| | E7 | 144 | 1.0M |
| | **total** | **8,020** | **18.5M** |
| gemini-3.5-flash-lite | E2 | 1,986 | 3.2M |
| | E3 | 1,600 | 2.6M |
| | E4 | 800 | 0.7M |
| | E8 | 200 | 0.3M |
| | E9 (incl. ~0.3M thought and output tokens) | 400 | 1.0M |
| | E10 | 400 | 0.7M |
| | **total** | **5,386** | **8.5M** (about 8.1M in, 0.4M out) |
| probes (done) | | 18 | |

| model | planned calls | cap | planned tokens | cap | free-tier limit (source) | pacing |
|---|---:|---:|---:|---:|---|---|
| gemini-decision-1 | 8,020 | **12,500** | 18.5M | **28M** | 200 RPM, 50k TPM, 10k RPD (rate-limits page) | TPM-bound: about 7.7 h of sending at the 40k TPM bucket; 2 days (E5(g) needs 12 h) |
| gemini-3.5-flash-lite | 5,386 | **7,500** | 8.5M | **12M** | **not in the docs** (AI Studio only) | at an assumed 1,000 RPD: 5.4 days; at 500 RPD: 11 days |

Per-thread calls: T1 (E1, E2, E3, E4, E9, E10, E11) D1 6,346, FL 5,186; T3 (E5, E8) D1 830,
FL 200; T4 (E6) D1 700; T5 (E7) D1 144.

Proposed cap: **at most 12,500 Decision 1 requests and 28M input tokens, 7,500 Flash-Lite
requests and 12M tokens, USD 0, within 7 calendar days.** The FL arm of E2 stays at 993 pairs:
all 1,920 would bring FL to 7,240 calls, no margin under the cap and more than 7 days at 1,000
RPD. If the Flash-Lite free-tier RPD turns out to be under ~800 (the first 429's
`QuotaFailure` details give the limit, or the user's AI Studio rate-limit page), cut in this
order before asking: E9 (-400), E10's FL arm (-400), E3 to 5 samples per order (-1,000), then E4's
FL arm to 250 items (-300); after all cuts FL is 3,286 calls, 6.6 days at 500 RPD. Any billable
call, a paid key, or more than 7 days stops the run and asks.

Run rules: one process per experiment, a client-side token bucket below the published limits
(D1: 150 RPM and 40k TPM, and a request larger than the bucket, such as E5(f) at about 52k tokens,
is sent alone after a full idle minute instead of waiting forever: `p11_big_999` shows the API
admits one; FL: set from the first observed limit), resume from the raw JSON already written (no
repeated calls after a crash), every 429 or 5xx saved as a failed record and counted against the
cap. D1 and FL calls for the same pairs interleave by day so a time-of-day effect cannot separate
them.
