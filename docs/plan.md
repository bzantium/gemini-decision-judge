# Experiment plan

Two judges on the same pairs. **D1** is `gemini-decision-1` through `POST /v1beta/decisions` with
one shared input (the conversation, then "Response A", then "Response B") and three questions:
`pref_choice` (choice, options `A`/`B`), `a_better` (noul) and `pref_score` (score, 7 levels from
"A much better" to "B much better", the HelpSteer3 scale). **FL** is `gemini-3.5-flash-lite`
through `generateContent` at temperature 0, `thinking_level=MINIMAL`, asked for JSON
`{"better": "A"|"B", "p_a": 0-100}`: a forced verdict plus a verbalized probability (logprobs are
not available on this model, `results/probe/p7_*`). Both judges see the same text and the same
instruction sentence. Every pair is asked in both orders. SDK retries are off; every call's
status, latency, `server-timing` and usage tokens are saved through `bench/harness.py`.

Data: **HS3** = HelpSteer3-Preference validation split (CC-BY-4.0), the 1,920 non-tie pairs;
label = sign of `overall_preference`; soft label = share of individual annotators preferring A.
**MTB** = MT-Bench human judgments (CC-BY-4.0), 1,814 (question, model pair, turn) items, of
which 1,262 have a non-tie majority; ties and splits are analysed separately, not scored.

Metrics: accuracy vs the human majority; binary ECE of P(A better) with 15 equal-mass bins (and
equal-width bins as a check), Brier score, log loss, reliability diagram; all with 1,000-sample
bootstrap 95% CIs over pairs, paired between judges. Order: flip rate (verdict changes with
order), mean P(first position) shift. D1's P(A) clamps are recorded (`noul` is clamped to
[0.01, 0.99]; `choice` is not documented as clamped).

| id | question (hypothesis) | serves | thread | setup | metric | repeats | API calls (est.) | status |
|---|---|---|---|---|---|---:|---:|---|
| E1 | H1, H2, H3, H8: D1 accuracy, calibration and order on HS3 | "Agreement and calibration" (core figure), "Swap the responses", per-domain table | T1 | D1, all 1,920 HS3 non-tie pairs x 2 orders, 3 questions per request | accuracy, ECE, Brier, log loss, reliability; flip rate; per domain; `pref_score` vs human strength (Spearman); P(A) vs annotator share | 1 per order (determinism tested in E5) | D1 3,840 | open |
| E2 | H1, H2, H3, H8: FL judge on the same pairs (the obvious baseline) | same sections, the comparison column | T1 | FL, stratified 995 HS3 pairs (all 245 STEM, 250 each of general, code, multilingual) x 2 orders; D1 results restricted to the same pairs for paired comparison | same as E1; verbalized-probability calibration | 1 per order | FL 1,990 | open |
| E3 | H1: is FL's calibration only bad because verbalized confidence is a weak method? (skeptic's first question) | "Agreement and calibration", the fair-baseline paragraph | T1 | FL at the model's default temperature (1.0), 5 samples per order, 150 stratified pairs; confidence = share of samples for A | ECE, Brier vs E1/E2 on the same 150 pairs | 5 samples | FL 1,500 | open |
| E4 | H8: does it replicate on expert labels? | "Agreement and calibration", replication paragraph | T1 | D1 on all 1,262 MTB non-tie items x 2 orders; FL on 400 of them x 2 orders | accuracy, ECE, flip rate, paired with D1; P(A) on tie/split items | 1 per order | D1 2,524; FL 800 | open |
| E5 | H4: is a question's answer the same alone, beside N others, and on a repeat call? | "Alone, beside 999 others, and again tomorrow" | T3 | 100 HS3 pairs, one order: (a) `pref_choice` alone; (b) +9 and (c) +99 unrelated filler questions; (d) +99 related ones (paraphrases and the reversed question "Is B better?"); (e) keys renamed and question order shuffled; (f) +999 short fillers on 30 pairs; (g) the E1 request repeated 2x, at least 12 h apart, on the same 100 | bitwise equality of `probabilities`, max abs difference if not | 1 per condition, 2 repeats for (g) | D1 730 | open |
| E6 | H5: what does packing several pairs into one input do? (the only way to judge many pairs per request) | same section, second half | T4 | 200 HS3 pairs, both orders: K = 2, 5, 20 pairs per input, one `choice` question per pair ("In pair k, which response is better?"), positions shuffled | mean abs change of P(A) vs E1, accuracy and ECE vs E1 on the same pairs, tokens per pair | 1 | D1 300 | open |
| E7 | H6, H7: latency vs questions per request and input size; cost per judged pair | "What a judged pair costs in time and tokens" | T5 | D1: input 128, 1k, 4k, 16k tokens (synthetic filler plus one HS3 pair) x 1, 10, 100, 1,000 short noul questions; 2 warm-ups discarded, 10 timed, sequential on one connection. Cost from E1/E2 usage at paid prices ($0.10/M for D1; $0.30/M in, $2.50/M out for FL, pricing page 2026-12-03) | client ms (median, min-max) and `server-timing` ms; ratio 100q/1q; $ per pair per judge | 10 timed | D1 192 | open |
| E8 | H4 for FL (the fair comparison): is the FL judge itself repeatable at temperature 0? | "Alone, beside 999 others...", one sentence; also bounds E2's noise | T3 | FL repeat of 100 E2 requests | verdict and `p_a` agreement | 1 repeat | FL 100 | open |
| E9 | H2, H3: does FL with its default thinking change the comparison? (skeptic: MINIMAL thinking is a strawman) | "Agreement and calibration", one paragraph | T1 | FL with default thinking, 200 stratified pairs x 2 orders | accuracy, ECE, flip rate, thought tokens, latency vs E2 | 1 | FL 400 | open |
| E10 | H1, H2: how much does D1's answer depend on the question wording? | "Agreement and calibration", caveat paragraph | T6 | D1, 200 stratified pairs x 2 orders x 2 paraphrased instruction texts (`choice` only) | accuracy and ECE spread across 3 wordings; mean abs P(A) change | 1 | D1 800 | open |
| E11 | context for H1/H2: how well do humans agree with each other? | "Agreement and calibration", the ceiling line | T1 | no API calls: HS3 individual annotator preferences, leave-one-out agreement with the majority; MTB inter-judge agreement | agreement ceiling | n/a | 0 | open |

Status: `open`, `running`, `done` (with the results.md section), `dropped` (with a reason),
`parked`, `needs approval`.

## What a skeptical expert asks first, and where it is answered

- The obvious baseline judge: E2 (Google's own named comparison model, prompted the standard way).
- "Verbalized confidence is a strawman": E3 (sampled confidence) and E9 (default thinking).
- Order swap: every E1, E2, E4 pair runs in both orders; flip rate is a headline metric.
- A second dataset and domain: E4 (MT-Bench, expert labels) and E1/E2 per HS3 domain (general,
  STEM, code, multilingual).
- Nondeterminism and repeat calls: E5(g) for D1, E8 for FL.
- "Batching" means two things here; both are tested: same-input companion questions (E5) and
  several pairs packed into one input (E6).
- Prompt sensitivity: E10.
- Human ceiling: E11.

## Budget (free tier only, USD 0)

Measured basis: a HS3 non-tie pair is 3,344 characters on average (about 850 tokens); a D1
request with the three questions on the probe pair used 820 tokens, choice alone 544
(`results/probe/p1`, `p3`); a FL request used 471-480 prompt tokens and 1-3 output tokens.
Assume about 1,200 tokens per D1 request and 1,000 per FL request on average.

| model | planned calls | + ~50% margin (cap) | tokens (est.) | free-tier limit (source) | pacing |
|---|---:|---:|---:|---|---|
| gemini-decision-1 | 8,386 | **12,500** | about 12M | 200 RPM, 50k TPM, 10k RPD (rate-limits page) | TPM-bound: ~240 min of saturated sending; split over 2 days by RPD |
| gemini-3.5-flash-lite | 4,790 | **7,500** | about 5M in, <50k out | **not in the docs** (AI Studio only) | at an assumed 1,000 RPD: 5 days; at 500 RPD: 10 days |
| probes (done) | 17 | | | | |

Proposed cap: **at most 12,500 Decision 1 and 7,500 Flash-Lite requests, USD 0, within 7
calendar days.** If the Flash-Lite free-tier RPD turns out to be under ~700 (the first 429's
`QuotaFailure` details give the limit, or the user's AI Studio rate-limit page), cut in this
order before asking: E9 (400), then E3 down to 100 pairs (-500), then E4's FL arm to 250 items
(-300). Any billable call, a paid key, or more than 7 days stops the run and asks.

Run rules: one process per experiment, a client-side token bucket below the published limits
(D1: 150 RPM and 40k TPM; FL: set from the first observed limit), resume from the raw JSON
already written (no repeated calls after a crash), every 429 or 5xx saved as a failed record and
counted against the cap. D1 and FL calls for the same pairs interleave by day so a time-of-day
effect cannot separate them.
