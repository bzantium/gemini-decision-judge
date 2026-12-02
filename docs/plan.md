# Experiment plan

One question: can you trust Decision 1's probabilities as a pairwise judge, and is it a better
deal than prompting Flash-Lite? Four `body` experiments answer it (E1 and E2 share the
calibration and order headlines, E5 gives the independence headline, E7 the cost headline);
`repo` checks make the comparison fair and live in `docs/checks.md`, each reaching the post as at
most one sentence (two or three in total) in its "How it was measured" note. Threads: T1 judging
quality, T3 independence and determinism, T5 cost.

Two judges on the same pairs. **D1** is `gemini-decision-1` through `POST /v1beta/decisions` with
one shared input (the conversation, then "Response A", then "Response B") and one question,
`pref_choice` (choice, options `A`/`B`): one verdict with its probability per request. **FL** is
`gemini-3.5-flash-lite` through `generateContent` with its default sampling (no `temperature`,
`top_p` or `top_k` is sent: they are ignored on this model, Gemini 3.6 release notes) and
`thinking_level=MINIMAL` (its default), asked for JSON `{"better": "A"|"B", "p_a": 0-100}`: a
forced verdict plus a verbalized probability (logprobs are not available on this model,
`results/probe/p7_*`). FL's probability is `p_a`; when `p_a` contradicts its own `better` field,
`p_a` is used and the conflicts are counted (`docs/checks.md`). Both judges see the same text and
the same instruction sentence. Every pair is asked in both orders. SDK retries are off; every
call's status, latency, `server-timing` and usage tokens are saved through `bench/harness.py`.

Data: **HS3** = HelpSteer3-Preference validation split (CC-BY-4.0), 1,000 pairs drawn uniformly
at random (fixed seed) from the 1,920 non-tie pairs; label = sign of `overall_preference`. The
labels are consensus-filtered: only the three most-agreeing annotations are released and on every
non-tie pair all annotators prefer the same response, so H1 on HS3 is calibration against
consensus-filtered labels (the post says so; E4 checks expert votes that do disagree). **MTB** =
MT-Bench human judgments (CC-BY-4.0), used only by the E4 check: 400 items drawn at random from
the 1,253 (question, model pair, turn) items with a majority under "more than half of all votes,
tie votes counted" (single-judge share reported).

Metrics (all probabilities clipped to [0.01, 0.99]; 1,000-sample paired bootstrap 95% CIs over
pairs). Body: accuracy vs the human majority, Brier score (the primary D1-vs-FL comparison), binary
ECE of P(A better) with 15 equal-width bins and its reliability diagram, all order-averaged (mean
of the two orders); flip rate (verdict changes with order); the longer-wins baseline as one
sentence (by characters it agrees with the HS3 majority on about 58% of all 1,920 pairs; recomputed
on the 1,000); $ per verdict and pairs per day. Repo (E12): single-order numbers, log loss, AUROC,
ECE and Brier after a Platt fit on a 50% split, per-call latency.

| id | question (hypothesis) | serves | where | thread | setup | metric | repeats | API calls (est.) | status |
|---|---|---|---|---|---|---|---:|---:|---|
| E1 | H1, H2, H3, H5: D1 verdicts and probabilities on HS3 | "Are the probabilities honest?" (reliability diagram, main figure), "Swap the responses", cost basis in "What a verdict costs" | body | T1 | D1, the 1,000 HS3 pairs x 2 orders, `pref_choice` alone per request | accuracy, Brier, ECE, reliability, order-averaged; flip rate; length baseline; usage tokens per verdict | 1 per order | D1 2,000 | running |
| E2 | H1, H2, H3, H5: the FL judge on the same pairs | the comparison column of the same three sections | body | T1 | FL, the same 1,000 pairs x 2 orders | same as E1 | 1 per order | FL 2,000 | running |
| E5 | H4: is a question's answer the same alone, beside other questions, and 12 hours later? | "Alone or beside 999 others" | body | T3 | 100 of the 1,000 pairs (random), first order: (a) `pref_choice` alone; (a') (a) repeated back to back, interleaved with the others (noise floor); (c) +99 unrelated short fillers; (d) +99 related questions on the same pair (paraphrases of `pref_choice`, the reversed "Is B better?"); (f) +999 short fillers on 30 pairs (one such request was accepted, `results/probe/p11_big_999.json`); (g) the E1 first-order call on the same 100 pairs, sent at least 12 h apart from the E5 session (no new calls) | bitwise equality of `probabilities` against (a), max abs difference if not, read against (a) vs (a'); the post leads with (d), the judging use, and reads (c)/(f) as a test of the vendor's claim | 1 per condition | D1 430 | running |
| E7 | H5: cost per verdict and pairs per day on a free key | "What a verdict costs" | body | T5 | no new calls: E1 and E2 usage on the same 1,000 pairs at paid list prices ($0.10/M for D1; $0.30/M in, $2.50/M out incl. thoughts for FL, pricing page 2026-12-03); pairs per day from measured tokens per request and the free-tier limits (FL's from AI Studio or the first 429) | $ per verdict per judge, one call and order-averaged; pairs/day per judge | n/a | 0 | open |
| E8 | H3 check: how often does FL's verdict change on a plain repeat? | "How it was measured" (FL's flip rate against its repeat noise) | repo | T3 | FL repeat of the E2 requests on the 100 E5 pairs, both orders | repeat-disagreement rate of verdict, mean abs `p_a` change | 1 repeat | FL 200 | running |
| E3 | H1 check: is FL only behind because verbalized confidence is weak? | "How it was measured" (one sentence on sampled confidence) | repo | T1 | the 100 E5 pairs, first order, 5 FL samples (E2 and E8 calls are samples 1 and 2, 3 new); confidence = share of samples for A | paired Brier vs E1/E2 on the same 100 | 5 samples | FL 300 | running |
| E4 | H1, H2 check: do calibration and accuracy hold on expert votes that disagree? | "How it was measured" (one sentence) | repo | T1 | D1 and FL on 400 MTB items x 2 orders, same requests as E1/E2 | accuracy, Brier, ECE, order-averaged, paired | 1 per order | D1 800; FL 800 | running |
| E12 | H1-H3 checks on E1/E2 records | "How it was measured" (one sentence) | repo | T1 | analysis only | single-order accuracy/Brier/ECE, log loss, AUROC, Platt-fit ECE/Brier, `p_a`/`better` conflicts, per-call latency (client and `server-timing`) | n/a | 0 | open |

Status: `open`, `running`, `done` (with the results.md or checks.md section), `dropped` (with a
reason), `parked`, `needs approval`.

Dropped or parked in round 3 (journal round 3 has the reasons): old E6 packing (parked,
`docs/notes.md`), E7's latency grid, E9 (FL with more thinking), E10 (wording), E11 (MT-Bench
ceiling), D1 on the other 920 HS3 pairs, per-domain results, the `pref_score` question, MT-Bench
per-judgment agreement and the Zheng et al. comparison, E5's +9 and renamed-key conditions, a separate late repeat for
E5(g) (E1's call is reused), the length splits (only the longer-wins baseline stays).

## What a skeptical expert asks first, and where it is answered

- The obvious baseline judge: E2 (Google's own named comparison model, prompted the standard way).
- "Verbalized confidence is a weak method": E3 (sampled confidence, scored with Brier).
- "Minimal thinking is a strawman": not run; MINIMAL is Flash-Lite's default, and the post says so
  in one limitation sentence.
- Order swap: every E1 and E2 pair runs in both orders; FL's flip rate is read against its repeat
  noise (E8).
- "It just prefers the longer answer": the longer-wins baseline (E1/E2, no calls).
- "Consensus-filtered labels are too easy": E4 (MT-Bench expert votes).
- Nondeterminism: E5(a') and E5(g) for D1, E8 for FL.
- "Calibrated but useless for ranking", "a Platt fit fixes it", "nobody runs both orders": E12.

## Budget (free tier only, USD 0)

Measured basis: a rendered HS3 non-tie pair is 5,906 characters on average with its context
(code 7,305, multilingual 4,231); at 4 characters per token (3 for multilingual) that is about
1,540 tokens. A short filler question costs about 51 input tokens (`results/probe/p5`,
`p11_big_999`: 51,385 tokens for the probe pair plus 1,000 questions), a full judging question
about 140. So a D1 `pref_choice` request is about 1,680 tokens, an MTB one about 910, an FL
request about 1,630 in and 20 out (`p7b`: 471 prompt tokens on a 1,807-character pair). D1 has no
`countTokens` (`p10_model_gemini-decision-1.json`), so the rate limiter estimates tokens from
characters per domain and corrects from each response's `usage.total_input_tokens`.

| model | experiment | calls | tokens (est.) |
|---|---|---:|---:|
| gemini-decision-1 | E1 | 2,000 | 3.4M |
| | E4 | 800 | 0.7M |
| | E5 ((a), (a') 0.34M; (c) 0.67M; (d) 1.55M; (f) 30 x ~52k = 1.56M; (g) reuses E1) | 430 | 4.1M |
| | **total** | **3,230** | **8.2M** |
| gemini-3.5-flash-lite | E2 | 2,000 | 3.3M |
| | E3 | 300 | 0.5M |
| | E4 | 800 | 0.7M |
| | E8 | 200 | 0.3M |
| | **total** | **3,300** | **4.8M** (about 4.7M in, 0.1M out) |
| probes (done) | | 18 | |

| model | planned calls | cap | planned tokens | cap | free-tier limit (source) | pacing |
|---|---:|---:|---:|---:|---|---|
| gemini-decision-1 | 3,230 | **5,000** | 8.2M | **12.5M** | 200 RPM, 50k TPM, 10k RPD (rate-limits page) | TPM-bound: about 3.4 h of sending at the 40k TPM bucket; 2 days (E5(g) needs 12 h) |
| gemini-3.5-flash-lite | 3,300 | **5,000** | 4.8M | **7M** | **not in the docs** (AI Studio only) | at an assumed 1,000 RPD: 3.3 days; at 500 RPD: 6.6 days |

Per-thread calls: T1 (E1, E2, E3, E4, E12) D1 2,800, FL 3,100; T3 (E5, E8) D1 430, FL 200; T5
(E7) 0.

Proposed cap: **at most 5,000 Decision 1 requests and 12.5M input tokens, 5,000 Flash-Lite
requests and 7M tokens, USD 0, within 7 calendar days** (about 50% above plan for both). If the Flash-Lite
free-tier RPD turns out to be under ~500 (the first 429's `QuotaFailure` details give the limit,
or the user's AI Studio rate-limit page), cut repo checks in this order before asking: E4's FL arm
to 200 items (-400), then E3 (-300); after both FL is 2,600 calls, 5.2 days at 500 RPD. Any
billable call, a paid key, or more than 7 days stops the run and asks.

Run rules: one process per experiment, a client-side token bucket below the published limits
(D1: 150 RPM and 40k TPM, and a request larger than the bucket, such as E5(f) at about 52k tokens,
is sent alone after a full idle minute instead of waiting forever: `p11_big_999` shows the API
admits one; FL: set from the first observed limit), resume from the raw JSON already written (no
repeated calls after a crash), every 429 or 5xx saved as a failed record and counted against the
cap. D1 and FL calls for the same pairs interleave by day so a time-of-day effect cannot separate
them.
